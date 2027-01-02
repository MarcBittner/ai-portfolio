"""Writes the PDFs, the page pictures and the hand-written facts. Needs fpdf2, Pillow and poppler."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from engine import build  # noqa: E402

ROOT = Path(__file__).parent.parent


def pictures(pdf, out_dir, dpi, width, quality):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(pdf), f"{tmp}/p"], check=True, timeout=120)
        for i, png in enumerate(sorted(Path(tmp).glob("p*.png")), 1):
            img = Image.open(png).convert("RGB")
            if width:
                img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
                img.save(out_dir / f"{pdf.stem}-p{i}.webp", "WEBP", quality=quality, method=6)
            else:
                img.save(out_dir / f"{pdf.stem}-p{i}.png")


def main(which, reading_dir=None):
    module = __import__(f"papers_{which}")
    papers = ROOT / ("papers" if which == "test" else "papers-practice")
    papers.mkdir(exist_ok=True)
    truth = {}
    for name, pages in module.DOCS.items():
        build(name, pages, papers / f"{name}.pdf")
        columns = {}
        for spec in pages:
            for block in spec["blocks"]:
                if block[0] == "table" and block[1]["head"]:
                    columns = {c: block[1]["header"] for c in block[1]["header"]}
            truth.setdefault(name, []).append(
                {
                    "right": spec["right"],
                    "facts": [
                        {"row": r, "col": c, "value": v, "columns": columns.get(c) if c in columns else None}
                        for r, c, v in spec["facts"]
                    ],
                }
            )
        if which == "test":
            pictures(papers / f"{name}.pdf", ROOT / "web" / "tiles", 90, 620, 45)
        if reading_dir:
            pictures(papers / f"{name}.pdf", Path(reading_dir), 110, None, 0)
    out = ROOT / ("src/pagesorter/data/truth.json" if which == "test" else "tools/truth_practice.json")
    out.write_text(json.dumps(truth, indent=1))
    pages = sum(len(v) for v in truth.values())
    facts = sum(len(p["facts"]) for v in truth.values() for p in v)
    print(len(truth), "files", pages, "pages", facts, "facts", {r: sum(p["right"] == r for v in truth.values() for p in v) for r in ("text", "ai", "person")})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
