"""A paper becomes words with a place on a page: PDF text by PDFium, scans by Tesseract."""

import io
import itertools
import os
import subprocess
from dataclasses import dataclass

import pypdfium2 as pdfium
from PIL import Image, ImageFilter

OCR_DPI = 300
SHOW_WIDTH = 1000


@dataclass(frozen=True)
class Word:
    text: str
    conf: float  # 0 to 100; PDF text is 100
    box: tuple[float, float, float, float]  # left, top, right, bottom as fractions of the page
    line: int


@dataclass
class Page:
    words: list[Word]
    image: bytes  # JPEG, what the boxes refer to
    how: str  # "PDF text" or "scan, read by OCR"

    def text(self) -> str:
        lines: dict[int, list[str]] = {}
        for word in self.words:
            lines.setdefault(word.line, []).append(word.text)
        return "\n".join(" ".join(parts) for _, parts in sorted(lines.items()))


def _jpeg(image: Image.Image) -> bytes:
    if image.width > SHOW_WIDTH:
        image = image.resize((SHOW_WIDTH, round(image.height * SHOW_WIDTH / image.width)), Image.LANCZOS)
    out = io.BytesIO()
    image.save(out, "JPEG", quality=72, optimize=True)
    return out.getvalue()


def _text_words(page) -> list[Word]:
    width, height = page.get_size()
    textpage = page.get_textpage()
    words, chars, boxes, line, last_y = [], [], [], 0, None

    def flush():
        if chars:
            left, bottom = min(b[0] for b in boxes), min(b[1] for b in boxes)
            right, top = max(b[2] for b in boxes), max(b[3] for b in boxes)
            place = (left / width, 1 - top / height, right / width, 1 - bottom / height)
            words.append(Word("".join(chars), 100.0, place, line))
        chars.clear()
        boxes.clear()

    for index in range(textpage.count_chars()):
        char = textpage.get_text_range(index, 1)
        if not char.strip():
            flush()
            continue
        box = textpage.get_charbox(index, loose=True)
        if last_y is not None and abs(box[1] - last_y) > 6:
            flush()
            line += 1
        last_y = box[1]
        chars.append(char)
        boxes.append(box)
    flush()
    textpage.close()
    return words


def _skew(image: Image.Image) -> float:
    """The angle at which the rows of writing are sharpest (a projection profile)."""
    small = image.resize((600, round(image.height * 600 / image.width))).point(lambda v: 255 if v < 140 else 0)

    def sharpness(angle: float) -> float:
        rows = list(small.rotate(angle, resample=Image.NEAREST, fillcolor=0).resize((1, small.height), Image.BOX)
                    .tobytes())
        return sum((a - b) ** 2 for a, b in itertools.pairwise(rows))

    return max((step / 4 for step in range(-16, 17)), key=sharpness)


def _ocr_words(image: Image.Image) -> list[Word]:
    raw = io.BytesIO()
    image.save(raw, "PPM")
    done = subprocess.run(
        ["tesseract", "stdin", "stdout", "--dpi", str(OCR_DPI), "--psm", "4", "-l", "eng", "tsv"],
        input=raw.getvalue(), capture_output=True, check=True, timeout=120,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    words, lines = [], {}
    for row in done.stdout.decode().splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) != 12 or cells[0] != "5" or not cells[11].strip():
            continue
        left, top, width, height = (int(v) for v in cells[6:10])
        line = lines.setdefault(tuple(cells[1:5]), len(lines))
        box = (left / image.width, top / image.height, (left + width) / image.width, (top + height) / image.height)
        words.append(Word(cells[11], float(cells[10]), box, line))
    return words


def _read_scan(page) -> Page:
    """Tessdoc's advice: about 300 DPI, level lines, little noise."""
    colour = page.render(scale=OCR_DPI / 72).to_pil().convert("RGB")
    grey = colour.convert("L")
    small = colour.resize((SHOW_WIDTH, round(colour.height * SHOW_WIDTH / colour.width)), Image.LANCZOS)
    del colour  # the large colour picture is not held while Tesseract runs
    angle = _skew(grey)
    grey = grey.rotate(angle, resample=Image.BICUBIC, fillcolor=255).filter(ImageFilter.MedianFilter(3))
    shown = small.rotate(angle, resample=Image.BICUBIC, fillcolor="white")
    return Page(_ocr_words(grey), _jpeg(shown), "scan, read by OCR")


def read_pdf(data: bytes) -> list[Page]:
    doc = pdfium.PdfDocument(data)
    pages = []
    for page in doc:
        words = _text_words(page)
        if words:
            shown = page.render(scale=100 / 72, grayscale=False).to_pil().convert("RGB")
            pages.append(Page(words, _jpeg(shown), "PDF text"))
            continue
        pages.append(_read_scan(page))
    doc.close()
    return pages
