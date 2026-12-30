"""Plain arithmetic on a screenshot's pixels, shared by the text measure (`contrast.py`)
and the icon and field measure (`parts.py`): the WCAG contrast of two colours, the
colours of a box, the colour and height of the letters in it, and the line a text field
draws under its text.

A box is a Pillow image (Pillow is loaded only when a box is handed in).
"""

import importlib
import io
from typing import Any

RGB = tuple[int, int, int]
MIN_SHARE = 0.004            # the strongest pixels making up this share of the box are the text
WORD_GAP = 8                 # points: a wider gap in a line of text is no space between words
ICON_WIDE = 32               # points: an icon in a text field is no wider
BUSY_COLOURS = 60            # more distinct colours than this may be a picture...
GROUND_SHARE = 0.5           # ...unless one colour fills this share of the box: a flat ground
LINE_SHARE = 0.8             # a line under a field's text crosses at least this share of it


def luminance(colour: RGB) -> float:
    """Relative luminance, as WCAG defines it."""
    def channel(v: int) -> float:
        c = v / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in colour)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: RGB, b: RGB) -> float:
    """The WCAG contrast ratio of two colours, from 1 (the same) to 21 (black on white)."""
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def picture_of(png: bytes) -> Any:
    """The screenshot, in the colours WCAG's arithmetic is for (sRGB). A real iPhone saves
    its screen in a wider range (Display P3) and says so in the file; the same numbers mean
    other colours there."""
    image = importlib.import_module("PIL.Image").open(io.BytesIO(png))
    profile = image.info.get("icc_profile")
    plain = image.convert("RGB")
    if not profile:
        return plain
    try:
        cms = importlib.import_module("PIL.ImageCms")
        return cms.profileToProfile(plain, io.BytesIO(profile), cms.createProfile("sRGB"))
    except Exception:                # a profile that cannot be used, or Pillow without it
        return plain


def busy(colours: list[tuple[int, RGB]]) -> bool:
    """These colours (`colours_of`) are a picture's, not those of letters on a flat ground.
    The soft edges of letters alone can make many shades (they do on a real iPhone), but
    then one colour, the ground, still fills most of the box."""
    return (len(colours) > BUSY_COLOURS
            and colours[0][0] < GROUND_SHARE * sum(n for n, _ in colours))


def field_line(box: Any) -> tuple[int, RGB] | None:
    """The line a text field draws under its text, wherever it is: on the field's edge or
    a few pixels above it (a classic Android field draws its underline inset). The lowest
    band of rows, in the bottom third of the box, that one colour other than the field's
    own crosses almost from side to side. Its first row, and its colour that stands out
    most from the field's; None when there is no such line."""
    width, height = box.size
    if width < 8 or height < 8:
        return None
    fill = colours_of(box)[0][1]
    top, colour = -1, fill
    for y in range(height - 1, height - 1 - height // 3, -1):
        n, main = colours_of(box.crop((0, y, width, y + 1)))[0]
        if n >= LINE_SHARE * width and _group(main) != _group(fill):
            top = y
            colour = max((colour, main), key=lambda c: ratio(c, fill))
        elif top >= 0:
            break                                # the line has ended
    return (top, colour) if top >= 0 else None


def without_icons(box: Any, background: RGB, unit: float) -> Any:
    """The box of a text field with the icons at its ends (a magnifier, a clear button)
    painted out, so that the text is not measured by them. `unit`: pixels in a point.

    What is drawn is split where a gap wider than a space between words runs from top to
    bottom. The widest part is the text; a part beside it no wider than an icon, and less
    than half as wide as the text, is an icon. The frame of the field, a line from side to
    side near its top or bottom, joins them all and is painted out first. Where it cannot
    be told (a word as short as an icon) the box is handed back as it is."""
    chops = importlib.import_module("PIL.ImageChops")
    image = importlib.import_module("PIL.Image")
    plain = image.new("RGB", box.size, background)
    differs = chops.difference(box, plain).convert("L").point(lambda v: 255 if v > 24 else 0)
    clean, near = box.copy(), box.height // 4
    for y in (*range(near), *range(box.height - near, box.height)):
        row = (0, y, box.width, y + 1)
        if differs.crop(row).histogram()[255] >= LINE_SHARE * box.width:
            differs.paste(0, row)
            clean.paste(background, row)
    parts: list[list[int]] = []                  # first and last column of each
    for x in range(box.width):
        if differs.crop((x, 0, x + 1, box.height)).getbbox() is None:
            continue
        if parts and x - parts[-1][1] <= WORD_GAP * unit:
            parts[-1][1] = x
        else:
            parts.append([x, x])
    if len(parts) < 2:
        return box
    first, last = max(parts, key=lambda p: p[1] - p[0])
    wide = min(ICON_WIDE * unit, (last - first) / 2)
    if any(b - a > wide for a, b in parts if a != first):
        return box
    out = plain.copy()
    out.paste(clean.crop((first, 0, last + 1, box.height)), (first, 0))
    return out


def _group(colour: RGB) -> RGB:
    return colour[0] >> 3, colour[1] >> 3, colour[2] >> 3


def letters_of(box: Any, background: RGB) -> Any:
    """The part of the box the letters are in. A short word in a row as wide as the screen
    covers so little of it that "the strongest share of the pixels" would be the letters'
    soft edges, not their strokes; within the letters' own box it is the strokes."""
    chops = importlib.import_module("PIL.ImageChops")
    plain = importlib.import_module("PIL.Image").new("RGB", box.size, background)
    differs = chops.difference(box, plain).convert("L").point(lambda v: 255 if v > 24 else 0)
    bounds = differs.getbbox()
    return box.crop(bounds) if bounds else box


def ink_of(colours: list[tuple[int, RGB]], background: RGB) -> RGB:
    """The colour of the letters: the contrast that the strongest `MIN_SHARE` of the
    pixels reach, in the letters' own box. Letters are drawn with soft edges in many
    shades, so no single shade covers much; taken together, the strongest of them are the
    middle of the strokes.

    Known limit: a text that shares its box with something darker (an icon beside a
    label) is measured by that. The review hands such boxes to the model as well."""
    total = sum(n for n, _ in colours)
    need = max(3, MIN_SHARE * total)
    seen = 0
    ranked = sorted((item for item in colours if item[1] != background),
                    key=lambda item: -ratio(item[1], background))
    for count, colour in ranked:
        seen += count
        if seen >= need:
            return colour
    return ranked[-1][1] if ranked else background


def ink_height(box: Any, background: RGB, ink: RGB | None = None) -> int:
    """How tall the letters are, in pixels: the rows of the box that hold anything clearly
    different from the background, or, given the letters' `ink`, close to it, so an icon
    of another colour beside the text does not make the text look larger than it is. For
    one line of text that is close to its size."""
    chops = importlib.import_module("PIL.ImageChops")
    image = importlib.import_module("PIL.Image")
    if ink is not None:
        near = chops.difference(box, image.new("RGB", box.size, ink)).convert("L")
        found = near.point(lambda v: 255 if v < 48 else 0).getbbox()
        if found:
            return int(found[3] - found[1])
    plain = image.new("RGB", box.size, background)
    differs = chops.difference(box, plain).convert("L").point(lambda v: 255 if v > 48 else 0)
    bounds = differs.getbbox()
    return bounds[3] - bounds[1] if bounds else 0


EDGE_ROWS = 64               # rows of a box looked at for the edges of letters
EDGE_REACH = 4               # pixels a letter's soft edge takes to go from ground to ink


def strokes(box: Any, background: RGB, ink: RGB) -> int:
    """The most times one row of the box goes from its background to its ink within a few
    pixels: the strokes of letters. A shade that changes slowly (a gradient, a blurred
    picture) has two colours as well, and no strokes."""
    toward = [i - b for i, b in zip(ink, background, strict=True)]
    length = sum(v * v for v in toward)
    if not length:
        return 0
    gray = box.load()
    most = 0
    for y in sorted({int((n + 0.5) * box.height / EDGE_ROWS) for n in range(EDGE_ROWS)}):
        count, ground = 0, -EDGE_REACH - 1       # where this row was last on the ground
        for x in range(box.width):
            share = sum((p - b) * t for p, b, t in
                        zip(gray[x, y], background, toward, strict=True)) / length
            if share < 0.25:
                ground = x
            elif share > 0.6 and x - ground <= EDGE_REACH:
                count += 1
                ground = -EDGE_REACH - 1         # one stroke, until the ground is seen again
        most = max(most, count)
    return most


def colours_of(box: Any, only: Any = None) -> list[tuple[int, RGB]]:
    """The box's colours, most common first. Near-identical shades are counted together
    (32 levels a channel), and each group is given its true average colour, so a ratio
    worked out from it is not shifted by the grouping. `only`: a mask as large as the box
    (0 or 255), to count the pixels where it is 255."""
    groups: dict[RGB, list[int]] = {}
    if only is not None:
        box = box.copy()
        box.putalpha(only)
    for count, (r, g, b, *alpha) in box.getcolors(maxcolors=box.width * box.height) or []:
        if alpha == [0]:
            continue
        group = groups.setdefault(_group((r, g, b)), [0, 0, 0, 0])
        group[0] += count
        group[1] += r * count
        group[2] += g * count
        group[3] += b * count
    merged = [(n, (round(r / n), round(g / n), round(b / n))) for n, r, g, b in groups.values()]
    return sorted(merged, key=lambda item: -item[0])


def hex_of(colour: RGB) -> str:
    """A colour as "#rrggbb"."""
    return "#{:02x}{:02x}{:02x}".format(*colour)
