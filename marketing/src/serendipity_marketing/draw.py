"""Draw a phrase on a picture: Roman capitals with a warm glow, an italic line below.

The only module that needs Pillow. Fonts: Marcellus and EB Garamond Italic, both under the SIL
Open Font License (fonts/*-OFL.txt).
"""

from __future__ import annotations

import io
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

SIZE = W, H = 1280, 720
MAX_BYTES = 2_000_000  # SPEC 1: a thumbnail is at most 2 MB
FONTS = Path(__file__).with_name("fonts")
CREAM = (255, 240, 200)
GLOWS = ((22, (255, 120, 20)), (7, (255, 170, 60)))
MAIN_SIZE, MAIN_SMALL, MAIN_MIN = 160, 110, 84  # largest; below SMALL use two lines; smallest
SUB_SIZE, SUB_MIN = 92, 60
MAIN_SPACE, SUB_SPACE = 0.07, 0.06  # letter spacing, as a part of the font size
MARGIN = 80


class DrawError(ValueError):
    """The words cannot be drawn, or cannot be read at a small size."""


def _main_font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / "Marcellus-Regular.ttf"), size)


def _sub_font(size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(FONTS / "EBGaramond-Italic.ttf"), size)
    font.set_variation_by_axes([600])
    return font


def _check_letters(text: str, font: ImageFont.FreeTypeFont) -> None:
    unknown = bytes(font.getmask("\uffff"))
    bad = sorted({c for c in text if not c.isspace() and bytes(font.getmask(c)) == unknown})
    if bad:
        raise DrawError(f"the font has no letter for: {' '.join(bad)}")


def _width(text: str, font: ImageFont.FreeTypeFont, space: float) -> float:
    return sum(font.getlength(c) for c in text) + space * font.size * (len(text) - 1)


def _fit(lines: list[str], make, size: int, space: float, width: float) -> ImageFont.FreeTypeFont:
    font = make(size)
    while size > 10 and max(_width(line, font, space) for line in lines) > width:
        size -= 2
        font = make(size)
    return font


def _two_lines(text: str) -> list[str]:
    """Split at the space that leaves the two lines closest in length."""
    words = text.split()
    cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    return list(min(cuts, key=lambda cut: max(map(len, cut)))) if cuts else [text]


def _write(draw: ImageDraw.ImageDraw, y: float, text: str, font, space: float, fill) -> None:
    x = (W - _width(text, font, space)) / 2
    for letter in text:
        draw.text((x, y), letter, font=font, fill=fill, anchor="ls")
        x += font.getlength(letter) + space * font.size


def _calmest(image: Image.Image, height: int) -> int:
    """The top of the calmest place for a text block: least detail, then darkest.

    The lowest place stays clear of the corner where YouTube shows the video's length.
    """
    grey = image.convert("L").filter(ImageFilter.GaussianBlur(2))
    edges = grey.filter(ImageFilter.FIND_EDGES)
    highest, lowest = 50, max(50, H - 80 - height)

    def unrest(top: int) -> float:
        box = (MARGIN, top, W - MARGIN, min(H, top + height))
        return ImageStat.Stat(edges.crop(box)).mean[0] * 6 + ImageStat.Stat(grey.crop(box)).mean[0] * 0.3

    return min((highest, (highest + lowest) // 2, lowest), key=unrest)


def check(main: str, sub: str = ""):
    """The lines and font sizes for these words. Raises DrawError if they cannot be used."""
    main, sub = re.sub(r"\bHZ\b", "Hz", " ".join(main.split()).upper()), " ".join(sub.split())
    if not main:
        raise DrawError("the main words are empty")
    _check_letters(main, _main_font(40))
    _check_letters(sub, _sub_font(40))

    room = W - 2 * MARGIN
    lines = [main]
    font = _fit(lines, _main_font, MAIN_SIZE, MAIN_SPACE, room)
    if font.size < MAIN_SMALL and " " in main:
        lines = _two_lines(main)
        font = _fit(lines, _main_font, MAIN_SIZE - 20, MAIN_SPACE, room)
    if font.size < MAIN_MIN:
        raise DrawError(f"the main words are too long to read on a phone: {main!r}")
    sub_font = _fit([sub], _sub_font, SUB_SIZE, SUB_SPACE, room - 60) if sub else None
    if sub_font and sub_font.size < SUB_MIN:
        raise DrawError(f"the second line is too long to read on a phone: {sub!r}")
    return lines, font, sub, sub_font


def draw(picture: Image.Image, main: str, sub: str = "") -> bytes:
    """A 1280x720 JPEG of `picture` with the words on it."""
    lines, font, sub, sub_font = check(main, sub)
    image = ImageOps.fit(picture.convert("RGB"), SIZE, Image.Resampling.LANCZOS)
    step = round(font.size * 0.98)
    height = round(font.size * 0.75) + step * (len(lines) - 1) + (round(sub_font.size * 1.35) if sub_font else 0)
    top = _calmest(image, height)

    # Darken softly behind the words, so that they stand out on any picture.
    shade = Image.new("L", SIZE, 0)
    ImageDraw.Draw(shade).rectangle((0, top - 40, W, top + height + 40), fill=175)
    image = Image.composite(Image.new("RGB", SIZE, (8, 5, 5)), image, shade.filter(ImageFilter.GaussianBlur(60)))

    letters = Image.new("L", SIZE, 0)
    pen = ImageDraw.Draw(letters)
    y = top + round(font.size * 0.75)
    for index, line in enumerate(lines):
        _write(pen, y + index * step, line, font, MAIN_SPACE, 255)
    y += step * (len(lines) - 1)
    black = Image.new("RGB", SIZE)
    for radius, colour in GLOWS:
        glow = letters.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, int(v * 1.5)))
        image = ImageChops.screen(image, Image.composite(Image.new("RGB", SIZE, colour), black, glow))
    image.paste(CREAM, mask=letters)

    if sub_font:
        y += round(sub_font.size * 1.1)
        _write(ImageDraw.Draw(image), y, sub, sub_font, SUB_SPACE, (255, 246, 225))
        _side_lines(image, y - round(sub_font.size * 0.27), _width(sub, sub_font, SUB_SPACE) / 2 + 40)
    return _jpeg(image)


def _side_lines(image: Image.Image, y: int, start: float) -> None:
    """A thin line on each side of the second line, fading out. Left out without room."""
    length = min(150, int(W / 2 - start - 30))
    if length < 40:
        return
    line = Image.new("RGB", (length, 3))
    for i in range(length):
        part = 1 - i / length
        line.paste((int(255 * part), int(200 * part), int(110 * part)), (i, 0, i + 1, 3))
    for x, strip in ((int(W / 2 + start), line), (int(W / 2 - start) - length, ImageOps.mirror(line))):
        box = (x, y, x + length, y + 3)
        image.paste(ImageChops.lighter(image.crop(box), strip), box)


def _jpeg(image: Image.Image) -> bytes:
    for quality in (93, 85, 75, 60):
        out = io.BytesIO()
        image.save(out, "JPEG", quality=quality, optimize=True)
        if out.tell() <= MAX_BYTES:
            break
    return out.getvalue()
