"""The approved artwork, filled from a lot record: what the printer is meant to print.

Every character has its own cell, so the checker knows where each one must be.
"""

from dataclasses import dataclass

import numpy as np
import zxingcpp
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 900, 560
PAPER, INK = 246, 22
ADVANCE = 0.62
SYMBOL_BOX = (640, 100, 220, 220)


@dataclass
class Cell:
    field: str
    index: int
    char: str
    x: int
    y: int
    w: int
    h: int
    size: int


def lines(record: dict) -> list[tuple[str, str, int, int]]:
    """(field, text, top, type size) for each printed line."""
    return [
        ("title", record["product"], 30, 44),
        ("ref", f"REF {record['ref']}", 108, 34),
        ("device", f"(01) {record['gtin']}", 170, 34),
        ("lot", f"LOT {record['lot']}", 232, 40),
        ("expiry", f"USE BY {record['expiry']}", 302, 40),
        ("storage", f"STORE {record['storage_low']} TO {record['storage_high']} °C", 374, 40),
        ("single_use", "SINGLE USE", 448, 30),
        ("artwork", f"ART TS-L7 REV {record['artwork']}", 500, 28),
    ]


def cells(record: dict) -> list[Cell]:
    out = []
    for field, text, top, size in lines(record):
        width = round(size * ADVANCE)
        for i, char in enumerate(text):
            out.append(Cell(field, i, char, 40 + i * width, top, width, round(size * 1.2), size))
    return out


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size)


def glyph(char: str, size: int) -> Image.Image:
    """One character in its cell, white on black (255 is ink)."""
    image = Image.new("L", (round(size * ADVANCE), round(size * 1.2)), 0)
    if char != " ":
        draw = ImageDraw.Draw(image)
        box = draw.textbbox((0, 0), char, font=font(size), stroke_width=1)
        x = (image.width - (box[2] - box[0])) / 2 - box[0]
        draw.text((x, 2), char, fill=255, font=font(size), stroke_width=1, stroke_fill=255)
    return image


def symbol_content(gtin: str, expiry: str, lot: str) -> str:
    year, month, day = expiry.split("-")
    return f"(01){gtin}(17){year[2:]}{month}{day}(10){lot}"


def symbol(content: str, side: int = SYMBOL_BOX[2]) -> Image.Image:
    barcode = zxingcpp.create_barcode(content, zxingcpp.BarcodeFormat.DataMatrix, gs1=True)
    modules = np.array(barcode.to_image(scale=1))
    return Image.fromarray(modules).resize((side, side), Image.NEAREST)


def render(record: dict, content: str | None = None) -> Image.Image:
    """The label as it should look. `content` overrides what the 2D code carries."""
    image = Image.new("L", (WIDTH, HEIGHT), PAPER)
    ImageDraw.Draw(image).rectangle((8, 8, WIDTH - 9, HEIGHT - 9), outline=INK, width=4)
    for cell in cells(record):
        mask = glyph(cell.char, cell.size)
        image.paste(INK, (cell.x, cell.y), mask)
    content = content or symbol_content(record["gtin"], record["expiry"], record["lot"])
    image.paste(symbol(content), SYMBOL_BOX[:2])
    return image
