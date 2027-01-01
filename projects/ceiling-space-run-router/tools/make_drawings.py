"""Draws the made-up size schedule as the images the app reads. Needs Pillow.

    python3 tools/make_drawings.py                 # the four drawings the page uses
    python3 tools/make_drawings.py --test 60 DIR   # random schedules with their true values, for measuring
"""
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
COLS = [("TAG", 120), ("KIND", 230), ("WIDTH (IN)", 160), ("HEIGHT (IN)", 170), ("DIAMETER (IN)", 190)]
KIND = {"S": "SUPPLY DUCT", "D": "DRAIN PIPE", "C": "CONDUIT"}
TAGS = [f"{k}-{n}" for k in "SDC" for n in range(1, 5)]

REV_A = {"S-1": (24, 10), "S-2": (20, 10), "S-3": (16, 8), "S-4": (12, 8), "D-1": 4, "D-2": 3, "D-3": 3, "D-4": 2,
         "C-1": 2, "C-2": 2, "C-3": 1, "C-4": 1}
REV_B = dict(REV_A, **{"S-1": (20, 12), "S-3": (18, 10), "D-1": 3, "C-1": 3})


def cells(schedule):
    rows = []
    for tag in TAGS:
        size = schedule[tag]
        duct = isinstance(size, tuple)
        rows.append([tag, KIND[tag[0]], str(size[0]) if duct else "-", str(size[1]) if duct else "-",
                     "-" if duct else str(size)])
    return rows


def draw(schedule, title):
    row_h, top, left = 40, 80, 30
    width = sum(w for _, w in COLS) + 2 * left
    image = Image.new("L", (width, top + row_h * 13 + 40), 255)
    pen = ImageDraw.Draw(image)
    head, body = ImageFont.truetype(BOLD, 19), ImageFont.truetype(FONT, 20)
    pen.text((left, 30), title, font=ImageFont.truetype(BOLD, 24), fill=0)
    table = [[name for name, _ in COLS]] + cells(schedule)
    for r, row in enumerate(table):
        x = left
        for (_, w), text in zip(COLS, row):
            pen.text((x + w / 2, top + r * row_h + row_h / 2), text, font=head if r == 0 else body, fill=0, anchor="mm")
            x += w
    for r in range(14):
        pen.line([(left, top + r * row_h), (width - left, top + r * row_h)], fill=40, width=2)
    x = left
    for _, w in COLS + [("", 0)]:
        pen.line([(x, top), (x, top + 13 * row_h)], fill=40, width=2)
        x += w
    return image


def smudge(image, seed, blots):
    """A poor scan: a little turned, soft, speckled, with grey smears over some sizes."""
    rng = random.Random(seed)
    image = image.copy()
    for row, col in blots:
        x = 30 + sum(w for _, w in COLS[:col]) + COLS[col][1] // 2
        y = 80 + 40 * (row + 1) + 20
        patch = image.crop((x - 28, y - 16, x + 28, y + 16)).filter(ImageFilter.GaussianBlur(2.6))
        veil = Image.new("L", patch.size, 110)
        image.paste(Image.blend(patch, veil, 0.35), (x - 28, y - 16))
    image = image.rotate(rng.uniform(-0.8, 0.8), resample=Image.BICUBIC, fillcolor=255)
    image = image.filter(ImageFilter.GaussianBlur(0.7))
    px = image.load()
    for _ in range(image.width * image.height // 90):
        x, y = rng.randrange(image.width), rng.randrange(image.height)
        px[x, y] = rng.choice((0, 60, 180, 255))
    return image


def save(image, path):
    image.save(path, optimize=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        count, out = int(sys.argv[2]), Path(sys.argv[3])
        out.mkdir(parents=True, exist_ok=True)
        rng = random.Random(7)
        for n in range(count):
            schedule = {t: (rng.choice([8, 10, 12, 14, 16, 18, 20, 24]), rng.choice([6, 8, 10, 12])) if t[0] == "S"
                        else rng.choice([2, 3, 4]) if t[0] == "D" else rng.choice([1, 2, 3, 4]) for t in TAGS}
            image = draw(schedule, f"MECHANICAL SCHEDULE - MADE-UP TEST DRAWING {n}")
            poor = n % 2 == 1
            if poor:
                blots = [(rng.randrange(12), rng.choice([2, 3, 4])) for _ in range(3)]
                image = smudge(image, n, blots)
            save(image, out / f"t{n:03}.png")
            (out / f"t{n:03}.json").write_text(json.dumps({"poor": poor, "rows": cells(schedule)}))
        return
    out = Path(__file__).resolve().parent.parent / "src/Web/wwwroot/drawings"
    out.mkdir(parents=True, exist_ok=True)
    for version, schedule in (("A", REV_A), ("B", REV_B)):
        clean = draw(schedule, f"MECHANICAL SCHEDULE - MADE-UP DRAWING - REVISION {version}")
        save(clean, out / f"schedule-{version}-clean.png")
        save(smudge(clean, 3, [(2, 2), (4, 4), (8, 4)]), out / f"schedule-{version}-smudged.png")


if __name__ == "__main__":
    main()
