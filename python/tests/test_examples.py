"""Every folder in examples/ gives exactly the expected error or warning codes."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from serendipity_format import errors, seal, validate, warnings, youtube_txt
from serendipity_format._json import loads

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
TEST_FILES = ("expected-error.txt", "expected-warning.txt")
SEALED_AT = datetime(2026, 12, 13, 15, 0, tzinfo=timezone.utc)


def example_folders() -> list[Path]:
    folders = sorted(EXAMPLES.glob("*/*"))
    assert folders, f"no examples under {EXAMPLES}"
    return folders


def expected(folder: Path, name: str) -> set[str]:
    path = folder / name
    return {path.read_text().strip()} if path.exists() else set()


class ExampleCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def copy(self, folder: Path) -> Path:
        """Copy an example under its own name, without the test metadata files."""
        target = self.tmp / folder.name
        shutil.copytree(folder, target, ignore=shutil.ignore_patterns(*TEST_FILES))
        return target


class TestExamples(ExampleCase):
    def test_codes(self) -> None:
        for folder in example_folders():
            with self.subTest(example=f"{folder.parent.name}/{folder.name}"):
                issues = validate(self.copy(folder))
                self.assertEqual({i.code for i in errors(issues)}, expected(folder, TEST_FILES[0]),
                                 [str(i) for i in issues])
                self.assertEqual({i.code for i in warnings(issues)}, expected(folder, TEST_FILES[1]),
                                 [str(i) for i in issues])

    def test_size_only_check_misses_same_size_change(self) -> None:
        folder = self.copy(EXAMPLES / "valid" / "minimal-video")
        video = folder / "video.mp4"
        video.write_bytes(bytes(len(video.read_bytes())))
        self.assertEqual(errors(validate(folder, checksums=False)), [])
        self.assertEqual({i.code for i in validate(folder)}, {"checksum_mismatch"})


class TestReproduceExamples(ExampleCase):
    """The library writes the same bytes as scripts/make_examples.py."""

    def test_seal_matches_ready_json(self) -> None:
        for folder in sorted((EXAMPLES / "valid").iterdir()):
            with self.subTest(example=folder.name):
                copy = self.copy(folder)
                (copy / "ready.json").unlink()
                seal(copy, sealed_at=SEALED_AT)
                self.assertEqual((copy / "ready.json").read_bytes(), (folder / "ready.json").read_bytes())

    def test_youtube_txt_matches(self) -> None:
        for folder in sorted((EXAMPLES / "valid").iterdir()):
            if (folder / TEST_FILES[1]).exists():
                continue  # the stale-youtube-txt example
            with self.subTest(example=folder.name):
                data = loads((folder / "metadata.json").read_bytes())
                self.assertEqual(youtube_txt(data), (folder / "youtube.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
