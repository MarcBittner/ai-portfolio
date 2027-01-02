"""Draws the made-up papers. A page is a list of blocks; a scan is a drawn page turned into a picture."""

import io
import random
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = Path("/usr/share/fonts/truetype")
UNI = FONTS / "dejavu" / "DejaVuSans.ttf"
HAND = FONTS / "dejavu" / "DejaVuSerif.ttf"


def title(text):
    return ("title", text)


def para(*texts):
    return ("para", texts)


def cols(left, right):
    return ("cols", left, right)


def table(header, rows, widths, lines="grid", caption=None, head=True, shade=False):
    return ("table", dict(header=header, rows=rows, widths=widths, lines=lines, caption=caption, head=head, shade=shade))


def stamp(text):
    return ("stamp", text)


def logo():
    return ("logo",)


def hand(text, row, col):
    """Handwriting beside the cell at (row, col) of the last table; the printed value is struck through."""
    return ("hand", text, row, col)


def page(*blocks, right="text", facts=(), scan=None, font="Helvetica", broken=False, margin=18):
    return dict(blocks=blocks, right=right, facts=list(facts), scan=scan, font=font, broken=broken, margin=margin)


def scan(angle=0.7, noise=10, faint=0.0, blur=0.0, layer=None):
    return dict(angle=angle, noise=noise, faint=faint, blur=blur, layer=layer)


def _pdf():
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_auto_page_break(False)
    pdf.set_compression(False)
    pdf.set_creation_date(datetime(2027, 1, 1, tzinfo=timezone.utc))
    return pdf


def _draw(pdf, spec, seed):
    rng = random.Random(seed)
    m = spec["margin"]
    font = spec["font"]
    if spec["broken"]:
        pdf.add_font("body", "", UNI)
        font = "body"
    bold = "" if spec["broken"] else "B"
    width = 210 - 2 * m
    y = m
    cells = []
    for block in spec["blocks"]:
        kind = block[0]
        if kind == "title":
            pdf.set_font(font, bold, 15)
            pdf.set_xy(m, y)
            pdf.cell(width, 8, block[1])
            y += 13
        elif kind == "para":
            pdf.set_font(font, "", 10.5)
            for text in block[1]:
                pdf.set_xy(m, y)
                pdf.multi_cell(width, 5.4, text, align="L")
                y = pdf.get_y() + 3.5
        elif kind == "cols":
            pdf.set_font(font, "", 10)
            half = (width - 9) / 2
            ends = []
            for x, side in ((m, block[1]), (m + half + 9, block[2])):
                cy = y
                for text in side:
                    pdf.set_xy(x, cy)
                    pdf.multi_cell(half, 5, text, align="L")
                    cy = pdf.get_y() + 3
                ends.append(cy)
            y = max(ends) + 2
        elif kind == "table":
            y, cells = _table(pdf, font, bold, m, y, block[1])
        elif kind == "stamp":
            pdf.set_draw_color(170, 30, 30)
            pdf.set_text_color(170, 30, 30)
            pdf.set_line_width(0.9)
            with pdf.rotation(9, 160, 250):
                pdf.ellipse(134, 240, 56, 22)
                pdf.set_font(font, bold, 13)
                pdf.set_xy(134, 247)
                pdf.cell(56, 8, block[1], align="C")
            pdf.set_draw_color(0)
            pdf.set_text_color(0)
            pdf.set_line_width(0.2)
        elif kind == "logo":
            img = Image.new("RGB", (220, 90), "white")
            d = ImageDraw.Draw(img)
            d.ellipse((6, 6, 84, 84), fill=(20, 100, 110))
            d.rectangle((38, 22, 52, 68), fill="white")
            d.rectangle((22, 38, 68, 52), fill="white")
            for i, w in enumerate((110, 90, 100)):
                d.rectangle((100, 22 + i * 18, 100 + w, 30 + i * 18), fill=(90, 90, 90))
            pdf.image(img, x=210 - m - 34, y=7, w=34)
        elif kind == "hand":
            _, text, r, c = block
            x0, y0, w, h = cells[r][c]
            pdf.set_draw_color(30, 50, 160)
            pdf.set_line_width(0.5)
            pdf.line(x0 + 1, y0 + h * 0.62, x0 + 15, y0 + h * 0.38)
            img = Image.new("RGBA", (420, 90), (255, 255, 255, 0))
            d = ImageDraw.Draw(img)
            f = ImageFont.truetype(str(HAND), 54)
            cx = 5
            for ch in text:
                d.text((cx, 8 + rng.randint(-5, 5)), ch, font=f, fill=(30, 50, 160, 255))
                cx += int(f.getlength(ch)) + rng.randint(-2, 2)
            pdf.image(img.rotate(4, expand=True, resample=Image.BICUBIC), x=x0 + 16, y=y0 - 2.5, w=28)
            pdf.set_draw_color(0)
            pdf.set_line_width(0.2)


def _table(pdf, font, bold, m, y, t):
    pdf.set_font(font, "", 10)
    if t["caption"]:
        pdf.set_font(font, bold, 11)
        pdf.set_xy(m, y)
        pdf.cell(100, 6, t["caption"])
        y += 8
    rows = ([t["header"]] if t["head"] else []) + t["rows"]
    widths = t["widths"]
    geometry = []
    for i, row in enumerate(rows):
        header = t["head"] and i == 0
        pdf.set_font(font, bold if header else "", 10)
        wraps = [pdf.multi_cell(w - 2, 5, str(v) or " ", dry_run=True, output="LINES") for v, w in zip(row, widths)]
        h = 5 * max(len(x) for x in wraps) + 2.4
        x = m
        boxes = []
        for value, lines, w in zip(row, wraps, widths):
            if t["shade"] and header:
                pdf.set_fill_color(225, 232, 235)
                pdf.rect(x, y, w, h, style="F")
            if t["lines"] == "grid":
                pdf.rect(x, y, w, h)
            if value != "":
                for k, line in enumerate(lines):
                    pdf.set_xy(x + 1, y + 1.2 + 5 * k)
                    pdf.cell(w - 2, 5, line)
            boxes.append((x, y, w, h))
            x += w
        if t["lines"] == "rules" and (header or i == len(rows) - 1):
            pdf.line(m, y + h, x, y + h)
        geometry.append(boxes)
        y += h
    return y + 5, geometry[1 if t["head"] else 0 :]


def _raster(pdf_bytes, dpi):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "p.pdf"
        src.write_bytes(pdf_bytes)
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", str(src), f"{tmp}/p"], check=True, timeout=60)
        return Image.open(f"{tmp}/p.png").convert("RGB")


def _scanned(spec, seed):
    rng = random.Random(seed)
    one = _pdf()
    one.add_page()
    _draw(one, spec, seed)
    s = spec["scan"]
    img = _raster(bytes(one.output()), 110).convert("L")
    img = img.rotate(s["angle"], fillcolor=248, resample=Image.BICUBIC)
    px = bytearray(img.tobytes())
    for i in range(len(px)):
        v = px[i] * (1 - s["faint"]) + 246 * s["faint"]
        px[i] = max(0, min(255, int(v + rng.gauss(0, s["noise"]) - 4)))
    img = Image.frombytes("L", img.size, bytes(px))
    if s["blur"]:
        img = img.filter(ImageFilter.GaussianBlur(s["blur"]))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=55)
    buf.seek(0)
    return buf


def _garble(text, rng):
    swaps = {"o": "0", "l": "1", "e": "c", "m": "rn", "a": "@", "i": "!", "s": "5", "B": "8", "t": "+"}
    return "".join(swaps.get(ch, ch) if rng.random() < 0.6 else ch for ch in text)


def _plain(spec):
    for block in spec["blocks"]:
        if block[0] == "title":
            yield block[1]
        elif block[0] == "para":
            yield from block[1]
        elif block[0] == "table":
            for row in [block[1]["header"], *block[1]["rows"]]:
                yield "  ".join(str(v) for v in row)


def _break_map(data, shift):
    """Rewrites the letters the font's character map names, keeping every byte offset."""

    def move(match):
        code = int(match.group(2), 16)
        if 97 <= code <= 122:
            code = 97 + (code - 97 + shift) % 26
        elif 65 <= code <= 90:
            code = 65 + (code - 65 + shift) % 26
        return match.group(1) + b"<%04X>" % code

    def section(match):
        return re.sub(rb"(<[0-9A-F]{4}> )<([0-9A-F]{4})>", move, match.group(0))

    return re.sub(rb"beginbfchar.*?endbfchar", section, data, flags=re.S)


def build(name, pages, path):
    pdf = _pdf()
    for number, spec in enumerate(pages, 1):
        seed = f"{name}-{number}"
        pdf.add_page()
        if not spec["scan"]:
            _draw(pdf, spec, seed)
            continue
        pdf.image(_scanned(spec, seed), x=0, y=0, w=210, h=297)
        if spec["scan"]["layer"]:
            rng = random.Random(seed + "layer")
            pdf.set_font("Helvetica", "", 10)
            with pdf.local_context(text_mode="INVISIBLE"):
                y = 20
                for line in _plain(spec):
                    pdf.set_xy(18, y)
                    text = _garble(line, rng) if spec["scan"]["layer"] == "poor" else line
                    pdf.multi_cell(174, 5.4, text, align="L")
                    y = pdf.get_y() + 1
    data = bytes(pdf.output())
    if any(p["broken"] for p in pages):
        data = _break_map(data, 3)
    Path(path).write_bytes(data)
