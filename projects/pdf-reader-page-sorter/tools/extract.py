"""Reads the PDFs once with pdfplumber and writes what the running demo needs. The tests read them again."""

import io
import json
import sys
from pathlib import Path

import pdfplumber
from PIL import Image, ImageFilter

ROOT = Path(__file__).parent.parent


def _ink(image):
    """Grey of the darkest strokes, after the speckle is filtered out: low is black ink, high is faint."""
    picture = Image.open(io.BytesIO(image["stream"].get_rawdata())).convert("L").filter(ImageFilter.MedianFilter(3))
    seen, total = 0, picture.width * picture.height
    for level, count in enumerate(picture.histogram()):
        seen += count
        if seen >= total / 3000:
            return level
    return 255


def read_page(page):
    words = page.extract_words(use_text_flow=True)
    images = []
    for image in page.images:
        share = (image["x1"] - image["x0"]) * (image["bottom"] - image["top"]) / (page.width * page.height)
        box = [round(image[k]) for k in ("x0", "top", "x1", "bottom")]
        images.append({"box": box, "share": round(min(share, 1), 3), "ink": _ink(image) if share > 0.7 else None})
    return {
        "width": round(page.width),
        "height": round(page.height),
        "text": page.extract_text(use_text_flow=True),
        "words": [[w["text"], *(round(w[k], 1) for k in ("x0", "x1", "top", "bottom"))] for w in words],
        "boxes": [[round(r[k], 1) for k in ("x0", "top", "x1", "bottom")] for r in page.rects],
        "images": images,
    }


def read_folder(folder):
    papers = {}
    for path in sorted(Path(folder).glob("*.pdf")):
        with pdfplumber.open(path) as pdf:
            papers[path.stem] = [read_page(p) for p in pdf.pages]
    return papers


def main():
    for folder, out in (("papers", "src/pagesorter/data/pages.json"), ("papers-practice", "tools/pages_practice.json")):
        (ROOT / out).write_text(json.dumps(read_folder(ROOT / folder), separators=(",", ":")))
        print(out, (ROOT / out).stat().st_size)


if __name__ == "__main__":
    sys.exit(main())
