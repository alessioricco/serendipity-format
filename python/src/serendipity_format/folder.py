"""Content folders: validate, verify, seal and write (SPEC sections 1, 4 and 5)."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from . import _json, metadata as meta, schema
from .issues import (
    CHECKSUM_MISMATCH,
    INVALID_FOLDER_NAME,
    INVALID_JSON,
    MISSING_FILE,
    NOT_READY,
    READY_SCHEMA,
    THUMBNAIL_COUNT,
    UNEXPECTED_FILE,
    UNLISTED_FILE,
    UNSUPPORTED_FORMAT_VERSION,
    YOUTUBE_TXT_MISMATCH,
    FormatError,
    Issue,
    errors,
)

READY = "ready.json"
METADATA = meta.FILE
YOUTUBE_TXT = "youtube.txt"
VIDEO = "video.mp4"
CAPTIONS = "captions"
SOURCE = "source"
REQUIRED_FILES = (VIDEO, METADATA, YOUTUBE_TXT)
THUMBNAILS = ("thumbnail.jpg", "thumbnail.jpeg", "thumbnail.png")
ALLOWED_FILES = frozenset((*REQUIRED_FILES, *THUMBNAILS, READY))
ALLOWED_DIRS = frozenset((CAPTIONS, SOURCE))

FOLDER_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
CAPTION_NAME = re.compile(r"([A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*)\.(vtt|srt)")


def _hidden(name: str) -> bool:
    return name.startswith(".")


def _entries(directory: Path) -> list[Path]:
    """Non-hidden entries, sorted by name for a stable issue order."""
    return sorted((p for p in directory.iterdir() if not _hidden(p.name)), key=lambda p: p.name)


def _folder(folder: str | Path) -> Path:
    path = Path(folder).resolve()
    if not path.is_dir():
        raise NotADirectoryError(f"not a folder: {folder}")
    return path


def _read_json(path: Path, rel: str) -> tuple[Any, Issue | None]:
    try:
        return _json.loads(path.read_bytes()), None
    except ValueError as exc:
        return None, Issue(INVALID_JSON, f"not valid JSON: {exc}", rel)


def sealable_files(folder: str | Path) -> dict[str, Path]:
    """The files that ready.json lists: all but ready.json, hidden files and source/."""
    root = _folder(folder)
    found: dict[str, Path] = {}

    def walk(directory: Path, prefix: str) -> None:
        for entry in _entries(directory):
            rel = prefix + entry.name
            if rel in (READY, SOURCE):
                continue
            if entry.is_dir():
                walk(entry, rel + "/")
            elif entry.is_file():
                found[rel] = entry

    walk(root, "")
    return found


def _sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _layout_issues(root: Path) -> list[Issue]:
    issues = []
    for entry in _entries(root):
        if entry.name in ALLOWED_FILES and entry.is_file():
            continue
        if entry.name in ALLOWED_DIRS and entry.is_dir():
            continue
        issues.append(Issue(UNEXPECTED_FILE, "not allowed at the top of the folder", entry.name))
    for name in REQUIRED_FILES:
        if not (root / name).is_file():
            issues.append(Issue(MISSING_FILE, "required file is missing", name))

    captions = root / CAPTIONS
    if captions.is_dir():
        languages: dict[str, str] = {}
        for entry in _entries(captions):
            rel = f"{CAPTIONS}/{entry.name}"
            match = CAPTION_NAME.fullmatch(entry.name)
            if not match or not entry.is_file():
                issues.append(Issue(UNEXPECTED_FILE, "captions must be <language>.vtt or <language>.srt", rel))
                continue
            language = match.group(1).lower()
            if language in languages:
                message = f"second caption file for language {match.group(1)} (first: {languages[language]})"
                issues.append(Issue(UNEXPECTED_FILE, message, rel))
            else:
                languages[language] = rel
    return issues


def _content_issues(root: Path) -> list[Issue]:
    """Every rule except ready.json: name, layout, metadata, thumbnail, youtube.txt."""
    issues = []
    if not FOLDER_NAME.fullmatch(root.name):
        message = f"folder name {root.name!r} must match ^[A-Za-z0-9][A-Za-z0-9._-]{{0,99}}$"
        issues.append(Issue(INVALID_FOLDER_NAME, message))
    issues += _layout_issues(root)

    data: Any = None
    metadata_ok = False
    if (root / METADATA).is_file():
        data, problem = _read_json(root / METADATA, METADATA)
        if problem:
            issues.append(problem)
        else:
            found = meta.check(data)
            issues += found
            metadata_ok = not found

    thumbnails = [name for name in THUMBNAILS if (root / name).is_file()]
    kind = data.get("kind") if isinstance(data, dict) else None
    if len(thumbnails) > 1:
        issues.append(Issue(THUMBNAIL_COUNT, f"more than one thumbnail: {', '.join(thumbnails)}"))
    elif not thumbnails and kind == "video":
        issues.append(Issue(THUMBNAIL_COUNT, "a folder with kind video needs a thumbnail"))

    if metadata_ok and (root / YOUTUBE_TXT).is_file():
        if (root / YOUTUBE_TXT).read_bytes() != meta.youtube_txt(data).encode("utf-8"):
            issues.append(Issue(
                YOUTUBE_TXT_MISMATCH,
                "differs from metadata.json; metadata.json wins",
                YOUTUBE_TXT,
                severity="warning",
            ))
    return issues


def _ready_issues(root: Path, checksums: bool) -> list[Issue]:
    path = root / READY
    if not path.is_file():
        return [Issue(NOT_READY, "no ready.json: the folder is not complete", READY)]
    ready, problem = _read_json(path, READY)
    if problem:
        return [problem]
    if isinstance(ready, dict) and "format_version" in ready:
        if not schema.json_equal(ready["format_version"], meta.FORMAT_VERSION):
            message = f"format_version {ready['format_version']!r} is not supported"
            return [Issue(UNSUPPORTED_FORMAT_VERSION, message, READY)]
    messages = schema.load("ready").errors(ready)
    listed_paths = [f["path"] for f in ready["files"]] if not messages else []
    duplicates = sorted({p for p in listed_paths if listed_paths.count(p) > 1})
    messages += [f"/files: {p!r} is listed more than once" for p in duplicates]
    if messages:
        return [Issue(READY_SCHEMA, m, READY) for m in messages]

    issues = []
    present = sealable_files(root)
    listed = {f["path"]: f for f in ready["files"]}
    for rel, entry in listed.items():
        if rel not in present:
            issues.append(Issue(MISSING_FILE, "listed in ready.json but missing", rel))
            continue
        size = present[rel].stat().st_size
        if size != entry["size"]:
            message = f"size {size} differs from {entry['size']} in ready.json"
            issues.append(Issue(CHECKSUM_MISMATCH, message, rel))
        elif checksums and _sha256(present[rel]) != entry["sha256"]:
            issues.append(Issue(CHECKSUM_MISMATCH, "SHA-256 differs from ready.json", rel))
    for rel in present:
        if rel not in listed:
            issues.append(Issue(UNLISTED_FILE, "present but not listed in ready.json", rel))
    return issues


def _unique(issues: list[Issue]) -> list[Issue]:
    seen: set[tuple[str, str | None]] = set()
    out = []
    for issue in issues:
        key = (issue.code, issue.path)
        if key not in seen:
            seen.add(key)
            out.append(issue)
    return out


def validate(folder: str | Path, *, checksums: bool = True) -> list[Issue]:
    """Every issue in a content folder. The folder may be uploaded if none is an error.

    With `checksums=False`, ready.json is checked by size only.
    """
    root = _folder(folder)
    return _unique(_content_issues(root) + _ready_issues(root, checksums))


def verify(folder: str | Path, *, checksums: bool = True) -> list[Issue]:
    """Only the ready.json checks: the folder is sealed and unchanged since sealing."""
    return _ready_issues(_folder(folder), checksums)


def _timestamp(value: datetime | None) -> str:
    if value is None:
        return meta.now()
    if value.tzinfo is None:
        raise ValueError("sealed_at must be timezone-aware")
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def seal(folder: str | Path, *, sealed_at: datetime | None = None) -> dict[str, Any]:
    """Write ready.json, making the folder complete (SPEC 5). Returns its content.

    Run it last, on the machine that will upload. Raises FormatError, and writes nothing,
    if the folder has errors other than not being sealed. An existing ready.json is
    replaced.
    """
    root = _folder(folder)
    problems = errors(_content_issues(root))
    if problems:
        raise FormatError(problems)
    files = [
        {"path": rel, "size": path.stat().st_size, "sha256": _sha256(path)}
        for rel, path in sorted(sealable_files(root).items())
    ]
    ready = {"format_version": meta.FORMAT_VERSION, "sealed_at": _timestamp(sealed_at), "files": files}
    _json.write_atomic(root / READY, _json.dumps(ready))
    return ready


def write_metadata(folder: str | Path, metadata: meta.Metadata | Mapping[str, Any]) -> None:
    """Write metadata.json and youtube.txt, creating the folder if needed.

    metadata.json is always written in the canonical form (key order of SPEC section 2,
    whole numbers without `.0`), so both libraries write the same bytes. Raises
    FormatError, and writes nothing, if the metadata is not valid. Removes ready.json
    first: a changed folder is not complete until it is sealed again.
    """
    data = metadata.to_dict() if isinstance(metadata, meta.Metadata) else dict(metadata)
    problems = meta.check(data)
    if problems:
        raise FormatError(problems)
    data = meta.Metadata.from_dict(data).to_dict()
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    (root / READY).unlink(missing_ok=True)
    _json.write_atomic(root / METADATA, _json.dumps(data))
    _json.write_atomic(root / YOUTUBE_TXT, meta.youtube_txt(data))
