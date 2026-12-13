"""Regenerate the example folders in examples/.

Run from the repository root:  python3 scripts/make_examples.py

Every folder under examples/valid/ must pass validation; every folder under examples/invalid/
must fail with the rule named in its `expected-error.txt`. A valid folder may have an
`expected-warning.txt` naming the one warning a validator must report. Neither file is part
of the folder format; both are ignored when listing files. Videos and images are tiny placeholder bytes: the
format does not inspect media content.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "examples"
SEALED_AT = "2026-12-13T15:00:00Z"
EXPECTED = "expected-error.txt"
EXPECTED_WARNING = "expected-warning.txt"

BASE = {
    "format_version": 1,
    "kind": "video",
    "producer": {"name": "example-producer", "version": "1.0.0"},
    "created_at": "2026-12-13T14:00:00Z",
    "duration_seconds": 600,
    "title": "A quiet planet at dusk",
    "description": "Ten minutes of slow ambient music over an alien landscape.",
    "tags": ["ambient", "sleep music", "space"],
    "language": "en",
    "made_for_kids": False,
    "contains_synthetic_media": False,
}

FULL = {
    **BASE,
    "producer": {"name": "farbound", "version": "2026.12.13"},
    "title": "Corundel: a pulsar and a giant planet over red sun oases",
    "description": "Under a red sun, Corundel's long days give way to long nights.\n\n"
    "Explore the whole universe: https://alien.serendipity.here",
    "tags": ["ambient", "binaural", "theta waves", "sleep music", "space"],
    "chapters": [
        {"start_seconds": 0, "title": "Dusk"},
        {"start_seconds": 120, "title": "The pulsar rises"},
        {"start_seconds": 300.5, "title": "Night over the oases"},
    ],
    "category": "alien",
    "social": {"caption": "A pulsar over red sun oases.", "hashtags": ["ambient", "space"]},
    "x-farbound": {"planet": "pl-1-0m2mfdp", "minutes": 10},
}

SHORT = {
    **BASE,
    "kind": "short",
    "producer": {"name": "aivideostudio"},
    "title": "How value is produced, in 30 seconds",
    "description": "The fence pattern, explained.",
    "tags": ["economics", "explainer"],
    "contains_synthetic_media": True,
}


THREE_CHAPTERS = [{"start_seconds": 0, "title": "A"},
                  {"start_seconds": 120, "title": "B"},
                  {"start_seconds": 300, "title": "C"}]

# 4990 characters: within the schema's 5000, but over it once the chapter lines are added.
LONG_DESCRIPTION = ("Slow ambient music over an alien landscape. " * 120)[:4990]


def drop_sealed_at(folder: Path) -> None:
    ready = json.loads((folder / "ready.json").read_text(encoding="utf-8"))
    del ready["sealed_at"]
    write_json(folder / "ready.json", ready)


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def chapter_time(seconds: float, long_video: bool) -> str:
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if long_video:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def youtube_txt(meta: dict) -> str:
    description = meta["description"]
    if meta.get("chapters"):
        long_video = meta["duration_seconds"] >= 3600
        lines = [f"{chapter_time(c['start_seconds'], long_video)} {c['title']}" for c in meta["chapters"]]
        description = description + "\n\n" + "\n".join(lines)
    tags = ", ".join(meta["tags"])
    return f"TITLE\n{meta['title']}\n\nDESCRIPTION\n{description}\n\nTAGS\n{tags}\n"


def seal(folder: Path) -> None:
    files = []
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if not path.is_file() or rel in ("ready.json", EXPECTED, EXPECTED_WARNING):
            continue
        if rel.startswith("source/") or any(part.startswith(".") for part in rel.split("/")):
            continue
        data = path.read_bytes()
        files.append({"path": rel, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    write_json(folder / "ready.json", {"format_version": 1, "sealed_at": SEALED_AT, "files": files})


def make(group: str, name: str, meta: dict, *, thumbnail: str | None = "thumbnail.jpg",
         captions: tuple[str, ...] = (), source: bool = False, sealed: bool = True,
         expected: str | None = None, warning: str | None = None,
         after_seal=None, before_seal=None) -> Path:
    folder = ROOT / group / name
    folder.mkdir(parents=True)
    (folder / "video.mp4").write_bytes(b"placeholder video bytes for " + name.encode())
    if thumbnail:
        (folder / thumbnail).write_bytes(b"placeholder thumbnail bytes")
    write_json(folder / "metadata.json", meta)
    (folder / "youtube.txt").write_text(youtube_txt(meta), encoding="utf-8")
    for language in captions:
        (folder / "captions").mkdir(exist_ok=True)
        (folder / "captions" / f"{language}.vtt").write_text(
            "WEBVTT\n\n00:00.000 --> 00:02.000\nHello.\n", encoding="utf-8"
        )
    if source:
        (folder / "source").mkdir()
        write_json(folder / "source" / "setup.json", {"seconds": 600, "fps": 60})
    if before_seal:
        before_seal(folder)
    if sealed:
        seal(folder)
    if after_seal:
        after_seal(folder)
    if expected:
        (folder / EXPECTED).write_text(expected + "\n", encoding="utf-8")
    if warning:
        (folder / EXPECTED_WARNING).write_text(warning + "\n", encoding="utf-8")
    return folder


def main() -> None:
    for group in ("valid", "invalid"):
        if (ROOT / group).exists():
            shutil.rmtree(ROOT / group)

    make("valid", "minimal-video", BASE)
    make("valid", "full-video", FULL, captions=("en", "it"), source=True)
    make("valid", "short", SHORT, thumbnail="thumbnail.png")
    make("valid", "short-without-thumbnail", SHORT, thumbnail=None)
    make("valid", "stale-youtube-txt", BASE,
         before_seal=lambda f: (f / "youtube.txt").write_text("TITLE\nAn older title\n"),
         warning="youtube_txt_mismatch")

    make("invalid", "not-sealed", BASE, sealed=False, expected="not_ready")
    make("invalid", "metadata-not-json", BASE,
         before_seal=lambda f: (f / "metadata.json").write_text('{"format_version": 1,\n'),
         expected="invalid_json")
    make("invalid", "ready-missing-sealed-at", BASE, after_seal=drop_sealed_at,
         expected="ready_schema")
    make("invalid", "description-too-long-with-chapters",
         {**BASE, "description": LONG_DESCRIPTION, "chapters": THREE_CHAPTERS},
         expected="description_too_long")
    make("invalid", "_leading-underscore", BASE, expected="invalid_folder_name")
    make("invalid", "wrong-format-version", {**BASE, "format_version": 2},
         expected="unsupported_format_version")
    make("invalid", "unknown-key", {**BASE, "visibility": "private"}, expected="metadata_schema")
    make("invalid", "publish-at-key", {**BASE, "publish_at": "2027-01-02T17:00:00Z"},
         expected="metadata_schema")
    make("invalid", "missing-required-key",
         {k: v for k, v in BASE.items() if k != "contains_synthetic_media"},
         expected="metadata_schema")
    make("invalid", "angle-brackets-in-title", {**BASE, "title": "Best <b>ambient</b>"},
         expected="metadata_schema")
    make("invalid", "tags-too-long", {**BASE, "tags": [f"tag number {i:02d}" for i in range(40)]},
         expected="tags_too_long")
    make("invalid", "two-chapters",
         {**BASE, "chapters": [{"start_seconds": 0, "title": "A"},
                               {"start_seconds": 300, "title": "B"}]},
         expected="metadata_schema")
    make("invalid", "chapters-too-close",
         {**BASE, "chapters": [{"start_seconds": 0, "title": "A"},
                               {"start_seconds": 5, "title": "B"},
                               {"start_seconds": 30, "title": "C"}]},
         expected="invalid_chapters")
    make("invalid", "chapters-not-from-zero",
         {**BASE, "chapters": [{"start_seconds": 10, "title": "A"},
                               {"start_seconds": 30, "title": "B"},
                               {"start_seconds": 60, "title": "C"}]},
         expected="invalid_chapters")
    make("invalid", "last-chapter-too-short",
         {**BASE, "chapters": [{"start_seconds": 0, "title": "A"},
                               {"start_seconds": 100, "title": "B"},
                               {"start_seconds": 595, "title": "C"}]},
         expected="invalid_chapters")
    make("invalid", "two-thumbnails", BASE,
         before_seal=lambda f: (f / "thumbnail.png").write_bytes(b"second thumbnail"),
         expected="thumbnail_count")
    make("invalid", "video-without-thumbnail", BASE, thumbnail=None, expected="thumbnail_count")
    make("invalid", "missing-video", BASE,
         after_seal=lambda f: (f / "video.mp4").unlink(), expected="missing_file")
    make("invalid", "extra-file", BASE,
         before_seal=lambda f: (f / "notes.txt").write_text("hi\n"), expected="unexpected_file")
    make("invalid", "changed-after-seal", BASE,
         after_seal=lambda f: (f / "video.mp4").write_bytes(b"re-rendered video bytes!!"),
         expected="checksum_mismatch")
    make("invalid", "file-added-after-seal", BASE, captions=(),
         after_seal=lambda f: ((f / "captions").mkdir(),
                               (f / "captions" / "en.vtt").write_text("WEBVTT\n")),
         expected="unlisted_file")
    print(f"wrote {sum(1 for _ in ROOT.glob('*/*'))} example folders under {ROOT}")


if __name__ == "__main__":
    main()
