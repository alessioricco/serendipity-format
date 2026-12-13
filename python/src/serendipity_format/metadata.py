"""metadata.json: the model, its rules (SPEC sections 2-4) and the generated texts."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping

from . import _json, schema
from .issues import (
    DESCRIPTION_TOO_LONG,
    INVALID_CHAPTERS,
    INVALID_JSON,
    METADATA_SCHEMA,
    TAGS_TOO_LONG,
    UNSUPPORTED_FORMAT_VERSION,
    FormatError,
    Issue,
)

FORMAT_VERSION = 1
MAX_TAGS_LENGTH = 500
MAX_DESCRIPTION_LENGTH = 5000
MIN_CHAPTER_SECONDS = 10
LONG_VIDEO_SECONDS = 3600
FILE = "metadata.json"


def _number(value: float) -> float | int:
    """Write 600.0 as 600, as Node does, so both libraries produce the same bytes."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


@dataclass(kw_only=True)
class Producer:
    name: str
    version: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"name": self.name}
        if self.version is not None:
            out["version"] = self.version
        return out


@dataclass(kw_only=True)
class Chapter:
    start_seconds: float
    title: str

    def to_dict(self) -> dict[str, Any]:
        return {"start_seconds": _number(self.start_seconds), "title": self.title}


@dataclass(kw_only=True)
class Social:
    caption: str | None = None
    hashtags: list[str] | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if self.caption is not None:
            out["caption"] = self.caption
        if self.hashtags is not None:
            out["hashtags"] = list(self.hashtags)
        return out


@dataclass(kw_only=True)
class Metadata:
    """The content of metadata.json (SPEC section 2).

    `extensions` holds the producer-specific `x-<name>` keys, which consumers ignore.
    """

    kind: str
    producer: Producer
    created_at: str
    duration_seconds: float
    title: str
    description: str
    tags: list[str]
    language: str
    made_for_kids: bool
    contains_synthetic_media: bool
    chapters: list[Chapter] | None = None
    category: str | None = None
    playlist_id: str | None = None
    social: Social | None = None
    extensions: dict[str, Any] = field(default_factory=dict)
    format_version: int = FORMAT_VERSION

    def to_dict(self) -> dict[str, Any]:
        """The JSON object, keys in the order of SPEC section 2. Not validated."""
        out: dict[str, Any] = {
            "format_version": self.format_version,
            "kind": self.kind,
            "producer": self.producer.to_dict(),
            "created_at": self.created_at,
            "duration_seconds": _number(self.duration_seconds),
            "title": self.title,
            "description": self.description,
            "tags": list(self.tags),
        }
        if self.chapters is not None:
            out["chapters"] = [c.to_dict() for c in self.chapters]
        out["language"] = self.language
        if self.category is not None:
            out["category"] = self.category
        if self.playlist_id is not None:
            out["playlist_id"] = self.playlist_id
        out["made_for_kids"] = self.made_for_kids
        out["contains_synthetic_media"] = self.contains_synthetic_media
        if self.social is not None:
            out["social"] = self.social.to_dict()
        out.update(self.extensions)
        return out

    def to_json(self) -> str:
        """The metadata.json text. Not validated; `write_metadata` validates."""
        return _json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Metadata:
        """Build from a parsed metadata.json. Raises FormatError if it is not valid."""
        issues = check(data)
        if issues:
            raise FormatError(issues)
        social = data.get("social")
        chapters = data.get("chapters")
        return cls(
            format_version=data["format_version"],
            kind=data["kind"],
            producer=Producer(**data["producer"]),
            created_at=data["created_at"],
            duration_seconds=data["duration_seconds"],
            title=data["title"],
            description=data["description"],
            tags=list(data["tags"]),
            chapters=None if chapters is None else [Chapter(**c) for c in chapters],
            language=data["language"],
            category=data.get("category"),
            playlist_id=data.get("playlist_id"),
            made_for_kids=data["made_for_kids"],
            contains_synthetic_media=data["contains_synthetic_media"],
            social=None if social is None else Social(**social),
            extensions={k: v for k, v in data.items() if k.startswith("x-")},
        )

    @classmethod
    def from_json(cls, text: str | bytes) -> Metadata:
        """Parse metadata.json text. Raises FormatError if it is not valid."""
        data = text.encode("utf-8") if isinstance(text, str) else text
        try:
            parsed = _json.loads(data)
        except ValueError as exc:
            raise FormatError([Issue(INVALID_JSON, f"not valid JSON: {exc}", FILE)]) from None
        if not isinstance(parsed, dict):
            raise FormatError([Issue(METADATA_SCHEMA, "/: must be of type object", FILE)])
        return cls.from_dict(parsed)


def now() -> str:
    """The current time in the format's RFC 3339 form, e.g. 2026-12-13T15:00:00Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _as_dict(metadata: Metadata | Mapping[str, Any]) -> Mapping[str, Any]:
    return metadata.to_dict() if isinstance(metadata, Metadata) else metadata


def tags_length(tags: list[str]) -> int:
    """Total tag length counted the YouTube way (SPEC 2.1)."""
    total = sum(len(t) + (2 if " " in t else 0) for t in tags)
    return total + max(len(tags) - 1, 0)


def chapter_time(seconds: float, long_video: bool) -> str:
    """`M:SS`, or `H:MM:SS` for a long video; seconds rounded down (SPEC 3)."""
    hours, rest = divmod(math.floor(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    if long_video:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{hours * 60 + minutes}:{secs:02d}"


def final_description(metadata: Metadata | Mapping[str, Any]) -> str:
    """The description sent to YouTube: `description` plus chapter lines (SPEC 3)."""
    data = _as_dict(metadata)
    chapters = data.get("chapters")
    if not chapters:
        return data["description"]
    long_video = data["duration_seconds"] >= LONG_VIDEO_SECONDS
    lines = [f"{chapter_time(c['start_seconds'], long_video)} {c['title']}" for c in chapters]
    return data["description"] + "\n\n" + "\n".join(lines)


def youtube_txt(metadata: Metadata | Mapping[str, Any]) -> str:
    """The youtube.txt text (SPEC 4)."""
    data = _as_dict(metadata)
    return (
        f"TITLE\n{data['title']}\n\n"
        f"DESCRIPTION\n{final_description(data)}\n\n"
        f"TAGS\n{', '.join(data['tags'])}\n"
    )


def _chapter_issues(chapters: list[Mapping[str, Any]], duration: float) -> list[str]:
    problems = []
    starts = [c["start_seconds"] for c in chapters]
    if starts[0] != 0:
        problems.append("the first chapter must start at 0")
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else duration
        if start >= duration:
            problems.append(f"chapter {i + 1} starts at or after the end of the video")
        elif end <= start:
            problems.append(f"chapter {i + 2} does not start after chapter {i + 1}")
        elif end - start < MIN_CHAPTER_SECONDS:
            problems.append(f"chapter {i + 1} lasts less than {MIN_CHAPTER_SECONDS} seconds")
    return problems


def check(data: Any, path: str = FILE) -> list[Issue]:
    """Every error in a parsed metadata.json (SPEC section 2), in a fixed order.

    An unknown `format_version` stops the check, as does a schema failure: the other rules
    need a well-formed object.
    """
    if isinstance(data, Mapping) and "format_version" in data:
        if not schema.json_equal(data["format_version"], FORMAT_VERSION):
            message = f"format_version {data['format_version']!r} is not supported"
            return [Issue(UNSUPPORTED_FORMAT_VERSION, message, path)]
    messages = schema.load("metadata").errors(data)
    if messages:
        return [Issue(METADATA_SCHEMA, m, path) for m in messages]

    issues = []
    length = tags_length(data["tags"])
    if length > MAX_TAGS_LENGTH:
        issues.append(Issue(TAGS_TOO_LONG, f"tags total {length} characters, over {MAX_TAGS_LENGTH}", path))
    if "chapters" in data:
        for problem in _chapter_issues(data["chapters"], data["duration_seconds"]):
            issues.append(Issue(INVALID_CHAPTERS, problem, path))
    length = len(final_description(data))
    if length > MAX_DESCRIPTION_LENGTH:
        message = f"description with chapter lines is {length} characters, over {MAX_DESCRIPTION_LENGTH}"
        issues.append(Issue(DESCRIPTION_TOO_LONG, message, path))
    return issues
