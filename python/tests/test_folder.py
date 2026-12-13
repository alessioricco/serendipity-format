"""Writing and sealing folders, and the rules the examples do not cover."""

from __future__ import annotations

import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

from serendipity_format import (
    FormatError,
    Metadata,
    Producer,
    errors,
    seal,
    validate,
    verify,
    write_metadata,
)
from serendipity_format.cli import main

REPO = Path(__file__).resolve().parents[2]


def metadata(**changes) -> Metadata:
    fields = dict(
        kind="video", producer=Producer(name="test", version="1"),
        created_at="2026-12-13T14:00:00Z", duration_seconds=60, title="A title",
        description="A description.", tags=["ambient"], language="en",
        made_for_kids=False, contains_synthetic_media=False,
    )
    fields.update(changes)
    return Metadata(**fields)


class FolderCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.folder = self.tmp / "my-video"
        write_metadata(self.folder, metadata())
        (self.folder / "video.mp4").write_bytes(b"video")
        (self.folder / "thumbnail.jpg").write_bytes(b"jpg")

    def codes(self, **kwargs) -> set[str]:
        return {i.code for i in validate(self.folder, **kwargs)}


class TestWriteAndSeal(FolderCase):
    def test_write_then_seal_is_valid(self) -> None:
        self.assertEqual(self.codes(), {"not_ready"})
        ready = seal(self.folder)
        self.assertEqual(validate(self.folder), [])
        self.assertEqual([f["path"] for f in ready["files"]],
                         ["metadata.json", "thumbnail.jpg", "video.mp4", "youtube.txt"])

    def test_write_metadata_from_dict_is_canonical(self) -> None:
        data = metadata(duration_seconds=60.0).to_dict()
        shuffled = dict(reversed(list(data.items())))
        write_metadata(self.folder, shuffled)
        written = (self.folder / "metadata.json").read_text(encoding="utf-8")
        self.assertEqual(written, metadata().to_json())
        self.assertIn('"duration_seconds": 60,', written)

    def test_write_metadata_unseals(self) -> None:
        seal(self.folder)
        write_metadata(self.folder, metadata(title="New title"))
        self.assertFalse((self.folder / "ready.json").exists())

    def test_write_metadata_rejects_invalid_and_writes_nothing(self) -> None:
        before = (self.folder / "metadata.json").read_bytes()
        with self.assertRaises(FormatError):
            write_metadata(self.folder, metadata(title="<b>"))
        self.assertEqual((self.folder / "metadata.json").read_bytes(), before)

    def test_seal_refuses_invalid_folder(self) -> None:
        (self.folder / "notes.txt").write_text("hi")
        with self.assertRaises(FormatError) as caught:
            seal(self.folder)
        self.assertEqual([i.code for i in caught.exception.issues], ["unexpected_file"])
        self.assertFalse((self.folder / "ready.json").exists())

    def test_seal_skips_source_and_hidden(self) -> None:
        (self.folder / "source").mkdir()
        (self.folder / "source" / "setup.json").write_text("{}")
        (self.folder / ".DS_Store").write_bytes(b"x")
        (self.folder / "captions").mkdir()
        (self.folder / "captions" / "en.vtt").write_text("WEBVTT\n")
        (self.folder / "captions" / ".hidden").write_text("x")
        paths = [f["path"] for f in seal(self.folder)["files"]]
        self.assertIn("captions/en.vtt", paths)
        self.assertFalse(any(p.startswith(("source", ".")) or "/." in p for p in paths))
        (self.folder / "source" / "log.txt").write_text("changed after sealing")
        self.assertEqual(validate(self.folder), [])

    def test_sealed_at(self) -> None:
        moment = datetime(2026, 12, 13, 16, 30, 5, 999, tzinfo=timezone(timedelta(hours=1)))
        self.assertEqual(seal(self.folder, sealed_at=moment)["sealed_at"], "2026-12-13T15:30:05Z")
        with self.assertRaises(ValueError):
            seal(self.folder, sealed_at=datetime(2026, 12, 13))

    def test_short_without_thumbnail(self) -> None:
        write_metadata(self.folder, metadata(kind="short"))
        (self.folder / "thumbnail.jpg").unlink()
        seal(self.folder)
        self.assertEqual(validate(self.folder), [])


class TestRules(FolderCase):
    def test_captions(self) -> None:
        captions = self.folder / "captions"
        captions.mkdir()
        (captions / "pt-BR.srt").write_text("1\n")
        (captions / "en.vtt").write_text("WEBVTT\n")
        seal(self.folder)
        self.assertEqual(validate(self.folder), [])
        for bad in ("en.srt", "english.vtt", "en.txt", "sub"):
            with self.subTest(name=bad):
                path = captions / bad
                path.mkdir() if bad == "sub" else path.write_text("x")
                self.assertIn("unexpected_file", self.codes())
                path.rmdir() if bad == "sub" else path.unlink()

    def test_folder_name(self) -> None:
        for name, ok in (("a", True), ("A.b_c-1", True), ("_x", False), ("a b", False), ("a" * 101, False)):
            with self.subTest(name=name):
                target = self.tmp / name
                shutil.copytree(self.folder, target)
                found = {i.code for i in validate(target)}
                self.assertEqual("invalid_folder_name" in found, not ok)
                shutil.rmtree(target)

    def test_required_name_as_directory(self) -> None:
        (self.folder / "video.mp4").unlink()
        (self.folder / "video.mp4").mkdir()
        self.assertTrue({"unexpected_file", "missing_file"} <= self.codes())

    def test_missing_file_reported_once(self) -> None:
        seal(self.folder)
        (self.folder / "video.mp4").unlink()
        issues = validate(self.folder)
        self.assertEqual([(i.code, i.path) for i in issues], [("missing_file", "video.mp4")])

    def test_ready_json_problems(self) -> None:
        ready = seal(self.folder)
        cases = {
            "unsupported_format_version": {**ready, "format_version": 2},
            "ready_schema": {**ready, "files": ready["files"] + ready["files"][:1]},
        }
        for code, content in cases.items():
            with self.subTest(code=code):
                (self.folder / "ready.json").write_text(json.dumps(content))
                self.assertEqual(self.codes(), {code})
        (self.folder / "ready.json").write_text("{")
        self.assertEqual(self.codes(), {"invalid_json"})

    def test_verify_checks_only_the_seal(self) -> None:
        seal(self.folder)
        (self.folder / "notes.txt").write_text("hi")
        self.assertEqual({i.code for i in verify(self.folder)}, {"unlisted_file"})
        self.assertEqual(self.codes(), {"unexpected_file", "unlisted_file"})

    def test_not_a_folder(self) -> None:
        with self.assertRaises(NotADirectoryError):
            validate(self.tmp / "nope")


class TestCli(FolderCase):
    def run_cli(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            status = main(list(args))
        return status, out.getvalue()

    def test_seal_and_validate(self) -> None:
        self.assertEqual(self.run_cli("validate", str(self.folder))[0], 1)
        status, out = self.run_cli("seal", str(self.folder))
        self.assertEqual(status, 0, out)
        status, out = self.run_cli("validate", "--no-checksums", str(self.folder))
        self.assertEqual(status, 0, out)
        self.assertTrue(out.strip().endswith("valid"))

    def test_seal_reports_errors(self) -> None:
        (self.folder / "notes.txt").write_text("hi")
        status, out = self.run_cli("seal", str(self.folder))
        self.assertEqual(status, 1)
        self.assertIn("unexpected_file", out)


class TestBundledSchemas(unittest.TestCase):
    def test_schemas_match_repository(self) -> None:
        bundled = REPO / "python" / "src" / "serendipity_format" / "schemas"
        for name in ("metadata.schema.json", "ready.schema.json"):
            with self.subTest(schema=name):
                self.assertEqual((bundled / name).read_bytes(), (REPO / "schema" / name).read_bytes(),
                                 "run: cp schema/*.schema.json python/src/serendipity_format/schemas/")


if __name__ == "__main__":
    unittest.main()
