"""PDF to page text. Image-only pages are OCR'd, trying each orientation."""

import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

DATA = Path(__file__).parent / "data"


@dataclass(frozen=True)
class Page:
    doc: str
    number: int
    text: str
    ocr: str = ""


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _tesseract(path: Path) -> tuple[str, float]:
    out = subprocess.run(["tesseract", str(path), "stdout", "--psm", "6", "tsv"], capture_output=True, text=True, check=True, timeout=60)
    words, confs = [], []
    for line in out.stdout.splitlines()[1:]:
        f = line.split("\t")
        if len(f) == 12 and f[11].strip() and float(f[10]) >= 0:
            words.append(f[11])
            confs.append(float(f[10]))
    score = sum(c for c in confs if c > 60) if confs else 0.0
    return " ".join(words), score


def ocr_image(image) -> tuple[str, int]:
    best = ("", -1.0, 0)
    with tempfile.TemporaryDirectory() as tmp:
        for angle in (0, 90, 180, 270):
            p = Path(tmp) / f"{angle}.png"
            image.rotate(angle, expand=True).save(p)
            text, score = _tesseract(p)
            if score > best[1]:
                best = (text, score, angle)
    return best[0], best[2]


def read_pdf(path: Path) -> list[Page]:
    doc = path.stem
    pages = []
    for n, page in enumerate(PdfReader(str(path)).pages, 1):
        text = norm(page.extract_text() or "")
        note = ""
        if len(text) < 20:
            if shutil.which("tesseract"):
                text, angle = ocr_image(page.images[0].image)
                note = f"tesseract OCR, page was rotated {(360 - angle) % 360} degrees"
            else:
                cached = json.loads((DATA / "ocr-cache.json").read_text())[doc]
                text, note = cached, "cached OCR text (tesseract not installed here)"
        else:
            text = re.sub(rf" {n}$", "", text)
        pages.append(Page(doc, n, norm(text), note))
    return pages


@lru_cache(maxsize=1)
def corpus() -> tuple[Page, ...]:
    return tuple(p for f in sorted(DATA.glob("*.pdf")) for p in read_pdf(f))
