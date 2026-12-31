"""channel.md: the shared cases in examples/channel-cases.json, and what JSON cannot say."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from serendipity_format import (
    ChannelFile,
    FormatError,
    read_channel_file,
    resolve_channel,
    validate,
    write_channel_file,
)

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
CASES = json.loads((EXAMPLES / "channel-cases.json").read_text("utf-8"))
LIST = "PLexample-aaaaaaa"


class ChannelCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def codes(self, call, *args, **kwargs) -> list[str]:
        with self.assertRaises(FormatError) as caught:
            call(*args, **kwargs)
        return [i.code for i in caught.exception.issues]


class TestResolve(ChannelCase):
    def test_shared_cases(self) -> None:
        for number, case in enumerate(CASES):
            with self.subTest(case["name"]):
                root = self.tmp / str(number)
                folder = root / case["folder"]
                folder.mkdir(parents=True)
                for name, text in case["files"].items():
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(text.encode("utf-8"))
                if "expected" in case:
                    self.assertEqual(asdict(resolve_channel(folder, root)), case["expected"])
                    continue
                with self.assertRaises(FormatError) as caught:
                    resolve_channel(folder, root)
                issues = caught.exception.issues
                self.assertEqual([[i.path, i.message] for i in issues], case["problems"])
                self.assertEqual({i.code for i in issues}, {"invalid_channel_file"})

    def test_folder_must_be_inside_the_root(self) -> None:
        (self.tmp / "a").mkdir()
        (self.tmp / "ab").mkdir()
        for folder in (self.tmp, self.tmp / "ab"):
            with self.assertRaisesRegex(ValueError, "not inside"):
                resolve_channel(folder, self.tmp / "a")
        with self.assertRaisesRegex(NotADirectoryError, "not a folder"):
            resolve_channel(self.tmp / "none", self.tmp)

    def test_files_above_the_root_are_ignored(self) -> None:
        (self.tmp / "channel.md").write_text("nonsense")
        (self.tmp / "a").mkdir()
        self.assertIsNone(resolve_channel(self.tmp / "a", self.tmp / "a").channel)


class TestReadAndWrite(ChannelCase):
    def test_round_trip(self) -> None:
        folder = self.tmp / "new" / "tree"
        write_channel_file(folder, channel="@ChannelA", playlist=f"https://www.youtube.com/playlist?list={LIST}")
        self.assertEqual((folder / "channel.md").read_bytes(), f"channel: @ChannelA\nplaylist: {LIST}\n".encode())
        self.assertEqual(read_channel_file(folder), ChannelFile(channel="@ChannelA", playlist_id=LIST))
        write_channel_file(folder, playlist=LIST)
        self.assertEqual(read_channel_file(folder), ChannelFile(playlist_id=LIST))
        self.assertIsNone(read_channel_file(self.tmp))

    def test_write_refuses_bad_values(self) -> None:
        folder = self.tmp / "none"
        for values in ({}, {"channel": ""}, {"channel": "ChannelA"}, {"playlist": "x"}, {"channel": " @ChannelA"},
                       {"channel": f"@ChannelA\nplaylist: {LIST}"}, {"channel": "@Channel\ud800"}):
            with self.subTest(values):
                self.assertEqual(self.codes(write_channel_file, folder, **values), ["invalid_channel_file"])
        self.assertFalse(folder.exists())

    def test_unreadable_files(self) -> None:
        (self.tmp / "channel.md").write_bytes(b"channel: @Channel\xff\n")
        self.assertEqual(self.codes(read_channel_file, self.tmp), ["invalid_channel_file"])
        (self.tmp / "channel.md").unlink()
        (self.tmp / "channel.md").mkdir()
        self.assertEqual(self.codes(read_channel_file, self.tmp), ["invalid_channel_file"])

    def test_not_in_a_video_folder(self) -> None:
        folder = self.tmp / "minimal-video"
        shutil.copytree(EXAMPLES / "valid" / "minimal-video", folder)
        self.assertEqual(self.codes(write_channel_file, folder, channel="@ChannelA"), ["unexpected_file"])
        (folder / "channel.md").write_text("channel: @ChannelA\n")
        self.assertIn("unexpected_file", [i.code for i in validate(folder)])


if __name__ == "__main__":
    unittest.main()
