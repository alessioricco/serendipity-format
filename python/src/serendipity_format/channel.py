"""channel.md: the YouTube channel and playlist of a folder tree (SPEC section 7)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from . import _json
from .issues import INVALID_CHANNEL_FILE, UNEXPECTED_FILE, FormatError, Issue

CHANNEL_FILE = "channel.md"

# Explicit character sets, the same in both libraries: \s and \w differ between Python and
# ECMA-262. A handle may use any script, but no spaces, invisible characters or ASCII
# punctuation other than . _ -
_HANDLE = re.compile(
    "@[^\\x00-,/:-@\\[-\\^`{-\\xa0\\u1680\\u2000-\\u200f\\u2028-\\u202f\\u205f-\\u206f\\u3000\\ud800-\\udfff\\ufeff]{3,30}"
)
_PLAYLIST_ID = re.compile(r"[A-Za-z0-9_-]{10,64}")
_PLAYLIST_LINK = re.compile(
    r"https?://(?:(?:www\.|m\.|music\.)?youtube\.com|youtu\.be)/[^?#]*"
    r"\?(?:[^#]*&)?list=([A-Za-z0-9_-]{10,64})(?:[&#].*)?"
)
_BLANK = " \t\r"


@dataclass(frozen=True, kw_only=True)
class ChannelFile:
    """The content of one channel.md. None: the file does not say."""

    channel: str | None = None
    playlist_id: str | None = None


@dataclass(frozen=True, kw_only=True)
class ChannelTarget:
    """Where a folder goes. None: no channel.md says, so the consumer's default applies.

    `channel_file` and `playlist_file` are the files that decided, relative to the root.
    """

    channel: str | None = None
    playlist_id: str | None = None
    channel_file: str | None = None
    playlist_file: str | None = None


def _playlist_id(value: str) -> str | None:
    if _PLAYLIST_ID.fullmatch(value):
        return value
    link = _PLAYLIST_LINK.fullmatch(value)
    return link.group(1) if link else None


def _parse(data: bytes, path: str) -> ChannelFile:
    problems: list[str] = []
    found: dict[str, str] = {}
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise FormatError([Issue(INVALID_CHANNEL_FILE, "not valid UTF-8", path)]) from None
    for number, line in enumerate(text.split("\n"), 1):
        line = line.strip(_BLANK)
        if not line:
            continue
        key, colon, value = line.partition(":")
        key, value = key.rstrip(_BLANK), value.lstrip(_BLANK)
        if not colon or key not in ("channel", "playlist"):
            problems.append(f"line {number}: must be 'channel: @handle' or 'playlist: ID or link'")
        elif key in found:
            problems.append(f"line {number}: second {key} line")
        else:
            found[key] = value
            if key == "channel" and not _HANDLE.fullmatch(value):
                problems.append(f"line {number}: the channel must be a handle such as @SomeHandle")
            if key == "playlist" and _playlist_id(value) is None:
                problems.append(f"line {number}: not a YouTube playlist ID or link")
    if problems:
        raise FormatError([Issue(INVALID_CHANNEL_FILE, p, path) for p in problems])
    playlist = found.get("playlist")
    return ChannelFile(
        channel=found.get("channel"),
        playlist_id=None if playlist is None else _playlist_id(playlist),
    )


def _read(directory: Path, path: str) -> ChannelFile | None:
    # Look at the names: Channel.md is found on a Mac but silently missed on Linux.
    names = sorted(p.name for p in directory.iterdir() if p.name.lower() == CHANNEL_FILE)
    for name in names:
        if name != CHANNEL_FILE:
            message = f"{name} must be named {CHANNEL_FILE}, in lower case"
            raise FormatError([Issue(INVALID_CHANNEL_FILE, message, path)])
    if not names:
        return None
    if not (directory / CHANNEL_FILE).is_file():
        raise FormatError([Issue(INVALID_CHANNEL_FILE, "not a file", path)])
    return _parse((directory / CHANNEL_FILE).read_bytes(), path)


def _directory(folder: str | Path) -> Path:
    path = Path(folder).resolve()
    if not path.is_dir():
        raise NotADirectoryError(f"not a folder: {folder}")
    return path


def read_channel_file(folder: str | Path) -> ChannelFile | None:
    """The channel.md directly in `folder`, or None if there is none.

    Raises FormatError if any line is bad: a mistake must never send a video elsewhere.
    """
    return _read(_directory(folder), CHANNEL_FILE)


def resolve_channel(folder: str | Path, root: str | Path) -> ChannelTarget:
    """The channel and playlist of `folder`, from the channel.md files of `root` down to it.

    A deeper file overrides a higher one, line by line; but naming another channel drops the
    playlist from above, because a playlist belongs to one channel. `root` must be the same
    fixed folder on every run, not the path chosen for one run. Raises FormatError if any
    file on the way is bad, ValueError if `folder` is not inside `root`.
    """
    top, target = _directory(root), _directory(folder)
    if not target.is_relative_to(top):
        raise ValueError(f"{folder} is not inside {root}")
    channel = playlist = channel_file = playlist_file = None
    directory, prefix = top, ""
    for part in (None, *target.relative_to(top).parts):
        if part is not None:
            directory, prefix = directory / part, f"{prefix}{part}/"
        path = prefix + CHANNEL_FILE
        found = _read(directory, path)
        if found is None:
            continue
        if found.channel is not None:
            if channel is None or found.channel.lower() != channel.lower():
                playlist = playlist_file = None
            channel, channel_file = found.channel, path
        if found.playlist_id is not None:
            playlist, playlist_file = found.playlist_id, path
    return ChannelTarget(
        channel=channel, playlist_id=playlist, channel_file=channel_file, playlist_file=playlist_file
    )


def write_channel_file(
    folder: str | Path, *, channel: str | None = None, playlist: str | None = None
) -> None:
    """Write channel.md in `folder`, creating the folder if needed and replacing the file.

    `playlist` is an ID or a link; the ID is written. Raises FormatError, and writes nothing,
    if a value is bad, if both are missing, or if `folder` is a video folder.
    """
    lines = []
    if channel is not None:
        lines.append(f"channel: {channel}")
    if playlist is not None:
        lines.append(f"playlist: {_playlist_id(playlist) or playlist}")
    if not lines:
        raise FormatError([Issue(INVALID_CHANNEL_FILE, "needs a channel or a playlist", CHANNEL_FILE)])
    text = "\n".join(lines) + "\n"
    if _parse(text.encode("utf-8", "replace"), CHANNEL_FILE) != ChannelFile(
        channel=channel, playlist_id=None if playlist is None else _playlist_id(playlist)
    ):
        raise FormatError([Issue(INVALID_CHANNEL_FILE, "a value has extra spaces or line breaks", CHANNEL_FILE)])
    root = Path(folder)
    if (root / "metadata.json").exists():
        message = "not allowed in a video folder; put it in a folder above"
        raise FormatError([Issue(UNEXPECTED_FILE, message, CHANNEL_FILE)])
    root.mkdir(parents=True, exist_ok=True)
    _json.write_atomic(root / CHANNEL_FILE, text)
