"""Changing a folder: open it, keep the originals, write through the library, undo."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from serendipity_format import Metadata, errors, validate, write_metadata

NOTES = Path("source", "marketing")  # consumers ignore source/, and the seal leaves it out
FIELDS = ("title", "description", "tags")  # all that this package may ever change


class ImproveError(RuntimeError):
    """The folder was not changed; the message says why."""


@dataclass(frozen=True)
class Result:
    before: Metadata
    after: Metadata
    changed: bool  # False when nothing was written
    reopened: bool  # the folder was sealed and must be sealed again


@dataclass(frozen=True)
class Folder:
    root: Path
    metadata: Metadata
    raw: bytes
    sealed: bool

    @property
    def notes(self) -> Path:
        return self.root / NOTES


def open_folder(folder: str | Path) -> Folder:
    """Read a folder. Refuses one with any error but a missing seal: sealing it again after
    our change would hide that it was already damaged."""
    root = Path(folder).resolve()
    found = errors(validate(root))
    problems = [i for i in found if i.code != "not_ready"]
    if problems:
        raise ImproveError("the folder has errors: " + "; ".join(str(i) for i in problems))
    raw = (root / "metadata.json").read_bytes()
    return Folder(root, Metadata.from_json(raw), raw, sealed=not found)


# The notes are plain text files. A tag cannot contain a comma, so joining is exact.
def _to_text(value: Any) -> str:
    return value if isinstance(value, str) else ",".join(value)


def _from_text(field: str, text: str) -> Any:
    if field == "tags":
        return text.split(",") if text else []
    return text


def _read(path: Path) -> str | None:
    return path.read_bytes().decode("utf-8") if path.is_file() else None


def _original_path(notes: Path, field: str, number: int) -> Path:
    return notes / (f"{field}.original.txt" if number == 1 else f"{field}.original-{number}.txt")


def _originals(notes: Path, field: str) -> list[Path]:
    """The kept originals of a field, oldest first."""
    found: list[Path] = []
    while (path := _original_path(notes, field, len(found) + 1)).is_file():
        found.append(path)
    return found


def source_value(folder: Folder, field: str) -> Any:
    """What to improve: the original if the current value is our own earlier result.

    Improving an improved text again and again would drift away from the facts.
    """
    current = getattr(folder.metadata, field)
    originals = _originals(folder.notes, field)
    if originals and _read(folder.notes / f"{field}.improved.txt") == _to_text(current):
        return _from_text(field, _read(originals[-1]) or "")
    return current


def change(folder: Folder, **values: Any) -> Result:
    """Write new values for some FIELDS, keeping what they replace in source/marketing/.

    A sealed folder is reopened (SPEC 5.1). Raises FormatError, and writes nothing, if a
    value breaks the format.
    """
    assert set(values) <= set(FIELDS)
    before = folder.metadata
    after = replace(before, **values)
    if after == before:
        return Result(before, before, changed=False, reopened=False)
    Metadata.from_dict(after.to_dict())
    if (folder.root / "metadata.json").read_bytes() != folder.raw:
        raise ImproveError("metadata.json changed in the meantime; run it again")

    changed = [field for field in values if getattr(before, field) != getattr(after, field)]
    folder.notes.mkdir(parents=True, exist_ok=True)
    for field in changed:
        source = _to_text(source_value(folder, field))
        originals = _originals(folder.notes, field)
        if not originals or _read(originals[-1]) != source:
            path = _original_path(folder.notes, field, len(originals) + 1)
            path.write_bytes(source.encode("utf-8"))
    write_metadata(folder.root, after)
    for field in changed:
        (folder.notes / f"{field}.improved.txt").write_bytes(_to_text(values[field]).encode("utf-8"))
    return Result(before, after, changed=True, reopened=folder.sealed)


def restore(folder: str | Path, only: str | None = None) -> Result:
    """Put back the title, description and tags that the last changes started from.

    `only` names one of FIELDS; without it, everything that was changed is put back.
    """
    opened = open_folder(folder)
    values = {}
    for field in FIELDS if only is None else (only,):
        if originals := _originals(opened.notes, field):
            values[field] = _from_text(field, _read(originals[-1]) or "")
    if not values:
        raise ImproveError(f"no original {only or 'text'} is kept in source/marketing/")
    before, after = opened.metadata, replace(opened.metadata, **values)
    if after == before:
        return Result(before, before, changed=False, reopened=False)
    write_metadata(opened.root, after)
    return Result(before, after, changed=True, reopened=opened.sealed)
