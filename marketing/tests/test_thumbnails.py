"""Thumbnails with words. Needs Pillow; in CI a missing Pillow is a failure, not a skip."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import unittest
from unittest import mock

from serendipity_format import seal, write_metadata
from serendipity_marketing import ImproveError, Phrase, make_thumbnails, restore_thumbnail, use_thumbnail
from test_marketing import FolderCase, TitleChat

try:
    from PIL import Image, ImageChops, ImageDraw

    from serendipity_marketing import draw
except ImportError:
    if os.environ.get("CI"):
        raise
    Image = None

WORDS = [Phrase("Corundel", "under a red sun"), Phrase("Red oases"), Phrase("Long nights", "ambient music")]


def picture(size=(1280, 720), colour=(60, 20, 30), kind="PNG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, kind)
    return out.getvalue()


def phrases(items=WORDS) -> str:
    return json.dumps({"phrases": [{"main": p.main, "sub": p.sub} for p in items]})


@unittest.skipUnless(Image, "Pillow is not installed")
class TestThumbnails(FolderCase):
    def setUp(self) -> None:
        super().setUp()
        (self.folder / "thumbnail.jpg").unlink()
        self.original_image = picture()
        (self.folder / "thumbnail.png").write_bytes(self.original_image)
        seal(self.folder)

    def test_make_changes_only_the_notes(self) -> None:
        before = self.snapshot()
        fake = TitleChat(phrases())
        made = make_thumbnails(self.folder, fake)
        self.assertEqual([p for p, _ in made], WORDS)
        self.assertEqual(json.loads(fake.reviews[0][1]["content"])["titles"][0]["title"], "Corundel under a red sun")
        after = self.snapshot()
        self.assertEqual({k: after[k] for k in before}, before)
        self.assertEqual(self.codes(), [])
        for _, path in made:
            with Image.open(path) as image:
                self.assertEqual((image.format, image.size), ("JPEG", (1280, 720)))
            self.assertLess(path.stat().st_size, 2_000_000)
        make_thumbnails(self.folder, words=WORDS[:1])
        self.assertFalse((self.notes / "thumbnail-2.jpg").exists())  # nothing left from the first run

    def test_use_seal_and_restore(self) -> None:
        made = make_thumbnails(self.folder, words=WORDS)
        self.assertTrue(use_thumbnail(self.folder, 2))
        self.assertEqual((self.folder / "thumbnail.jpg").read_bytes(), made[1][1].read_bytes())
        self.assertFalse((self.folder / "thumbnail.png").exists())
        self.assertEqual(self.codes(), ["not_ready"])
        seal(self.folder)
        self.assertEqual(self.codes(), [])
        self.assertFalse(use_thumbnail(self.folder, 2))
        self.assertEqual(self.codes(), [])  # still sealed
        # A second round draws on the clean original, never on words already drawn.
        again = make_thumbnails(self.folder, words=WORDS)
        self.assertEqual(again[1][1].read_bytes(), (self.folder / "thumbnail.jpg").read_bytes())
        use_thumbnail(self.folder, 1)
        self.assertTrue(restore_thumbnail(self.folder))
        self.assertEqual((self.folder / "thumbnail.png").read_bytes(), self.original_image)
        self.assertFalse((self.folder / "thumbnail.jpg").exists())
        self.assertFalse(restore_thumbnail(self.folder))

    def test_a_new_producer_picture_becomes_the_original(self) -> None:
        make_thumbnails(self.folder, words=WORDS)
        use_thumbnail(self.folder, 1)
        newer = picture(colour=(0, 0, 90), kind="JPEG")
        (self.folder / "thumbnail.jpg").write_bytes(newer)
        make_thumbnails(self.folder, words=WORDS)
        use_thumbnail(self.folder, 1)
        restore_thumbnail(self.folder)
        self.assertEqual((self.folder / "thumbnail.jpg").read_bytes(), newer)

    def test_refusals(self) -> None:
        for call, reason in (
            (lambda: use_thumbnail(self.folder, 1), "run thumbnails first"),
            (lambda: restore_thumbnail(self.folder), "no original"),
            (lambda: make_thumbnails(self.folder, words=[Phrase("")]), "empty"),
            (lambda: make_thumbnails(self.folder, words=[Phrase("夜の街")]), "no letter for"),
            (lambda: make_thumbnails(self.folder, words=[Phrase("Extraordinarilylongword")]), "too long"),
            (lambda: make_thumbnails(self.folder, words=WORDS * 2), "1 to 3"),
            (lambda: make_thumbnails(self.folder, words=WORDS, at=600), "it lasts 600"),
        ):
            with self.subTest(reason), self.assertRaisesRegex(ImproveError, reason):
                call()
        self.assertEqual(self.codes(), [])
        make_thumbnails(self.folder, words=WORDS[:1])
        with self.assertRaisesRegex(ImproveError, "no thumbnail 2"):
            use_thumbnail(self.folder, 2)
        write_metadata(self.folder, self.metadata() | {"created_at": "2027-01-01T00:00:00Z"})
        with self.assertRaisesRegex(ImproveError, "older export"):
            use_thumbnail(self.folder, 1)
        write_metadata(self.folder, self.metadata() | {"kind": "short"})
        with self.assertRaisesRegex(ImproveError, "Shorts"):
            make_thumbnails(self.folder, words=WORDS)

    def test_a_picture_that_cannot_be_read(self) -> None:
        (self.folder / "thumbnail.png").write_bytes(b"not a picture")
        seal(self.folder)
        with self.assertRaisesRegex(ImproveError, "cannot read the picture"):
            make_thumbnails(self.folder, words=WORDS)

    def test_bad_phrases_are_dropped_or_sent_back(self) -> None:
        bad = [Phrase("7 suns"), Phrase("A main line that is too long"), Phrase("corundel", "Under a red sun"), Phrase("夜")]
        fake = TitleChat(phrases([*bad, *WORDS]))
        self.assertEqual([p for p, _ in make_thumbnails(self.folder, fake)][-1], WORDS[-1])
        fake = TitleChat(phrases(), phrases([Phrase("Pulsar"), *WORDS[:2]]), rejects=["Long nights ambient music"])
        make_thumbnails(self.folder, fake)
        self.assertIn("'Long nights / ambient music' goes too far", fake.asked[1][-1]["content"])

    def test_capitals_keep_the_unit_hz(self) -> None:
        self.assertEqual(draw.check("6 hz beats")[0], ["6 Hz BEATS"])

    def test_words_go_on_the_calm_part(self) -> None:
        for busy, calm in (((0, 0, 1280, 380), (0, 420, 1280, 720)), ((0, 340, 1280, 720), (0, 0, 1280, 300))):
            with self.subTest(busy=busy):
                base = Image.new("RGB", (1280, 720), (40, 40, 40))
                pen = ImageDraw.Draw(base)
                for x in range(busy[0], busy[2], 16):
                    pen.line((x, busy[1], x, busy[3]), fill="white", width=5)
                with Image.open(io.BytesIO(draw.draw(base, "Calm"))) as image:
                    cream = [image.crop(box).convert("RGB").getcolors(1 << 20) for box in (busy, calm)]
                near = [sum(n for n, c in colours if ImageChops and sum(abs(a - b) for a, b in zip(c, draw.CREAM)) < 24)
                        for colours in cream]
                self.assertGreater(near[1], near[0] * 5)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is not installed")
    def test_a_frame_of_the_video(self) -> None:
        video = self.folder / "video.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=2", str(video)], check=True)
        seal(self.folder)
        _, path = make_thumbnails(self.folder, words=WORDS[:1], at=1)[0]
        with Image.open(path) as image:
            red, _, blue = image.convert("RGB").getpixel((640, 700))
        self.assertGreater(blue, red + 60)
        with self.assertRaisesRegex(ImproveError, "no frame at 500 seconds"):
            make_thumbnails(self.folder, words=WORDS[:1], at=500)

    def test_without_ffmpeg(self) -> None:
        with mock.patch.dict(os.environ, {"PATH": ""}), self.assertRaisesRegex(ImproveError, "needs ffmpeg"):
            make_thumbnails(self.folder, words=WORDS, at=1)


if __name__ == "__main__":
    unittest.main()
