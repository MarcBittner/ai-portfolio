"""Cut the approved passages out of the two sample PDFs named in the README.

Usage: python scripts/extract_text.py fy2027.pdf fy2025.pdf
Needs pdfplumber. The PDFs are not kept in the repository.
"""

import json
import sys
from pathlib import Path

import pdfplumber

OUT = Path(__file__).resolve().parents[1] / "src" / "studyhelper" / "data"
# (page index, left edge, right edge, bottom edge): the two columns of pages G5 and G16.
# The bottom edge stops above the publisher's own flow charts, which are not guideline text.
COLUMNS_FY2027 = [(4, 0, 350, 760), (4, 350, 666, 433), (5, 0, 336, 430), (5, 336, 666, 420)]
COLUMNS_FY2025 = [(4, 0, 350, 760), (4, 350, 666, 433), (5, 0, 336, 440), (5, 336, 666, 420)]
# (section, heading as printed, first words of the heading line, words the passage ends before)
SECTIONS = [
    ("I.B.4", "Signs and symptoms", "4. Signs and symptoms", "5. Conditions that are an"),
    ("I.B.5", "Conditions that are an integral part of a disease process", "5. Conditions that are an",
     "6. Conditions that are not"),
    ("I.B.6", "Conditions that are not an integral part of a disease process", "6. Conditions that are not",
     "7. Multiple coding"),
    ("I.B.7", "Multiple coding for a single condition", "7. Multiple coding", "8. Acute and Chronic"),
    ("I.B.8", "Acute and chronic conditions", "8. Acute and Chronic", "9. Combination Code"),
    ("I.B.9", "Combination code", "9. Combination Code", "10. Sequela"),
    ("I.B.10", "Sequela (late effects)", "10. Sequela", "11. Impending"),
    ("I.B.11", "Impending or threatened condition", "11. Impending", "12. Reporting Same"),
    ("I.B.12", "Reporting the same diagnosis code more than once", "12. Reporting Same", "13. Laterality"),
    ("I.B.13", "Laterality", "13. Laterality", "This code may be assigned"),
    ("I.C.6.b.6", "Chronic pain syndrome", "6) Chronic pain syndrome", "7. Chapter 7"),
    ("I.C.7.a.1", "Assigning glaucoma codes", "1) Assigning Glaucoma", "2) Bilateral glaucoma"),
    ("I.C.7.a.2", "Bilateral glaucoma with same type and stage", "2) Bilateral glaucoma", "3) Bilateral glaucoma"),
    ("I.C.7.a.3", "Bilateral glaucoma with different types or stages", "3) Bilateral glaucoma",
     "4) Patient admitted"),
    ("I.C.7.a.4", "Stage changes during the admission", "4) Patient admitted", "5) Indeterminate stage"),
    ("I.C.7.a.5", "Indeterminate stage glaucoma", "5) Indeterminate stage", "b. Blindness"),
    ("I.C.7.b", "Blindness", "b. Blindness", "8. Chapter 8"),
]
# Headings that run over two printed lines, so the second line is not read as body text.
HEADING_TAILS = {"admission"}


def lines(path, columns):
    out = []
    with pdfplumber.open(path) as pdf:
        for page, x0, x1, bottom in columns:
            crop = pdf.pages[page].crop((x0, 55, x1, bottom))
            for line in crop.extract_text_lines():
                if any(mark in line["text"] for mark in ("ICD-10-CM Official Guidelines", "FY 20", "(October 1,")):
                    continue
                out.append(line["text"].strip())
    return out


def join(parts):
    text = ""
    for part in parts:
        text += part if not text or text.endswith(("/", "-")) else " " + part
    return text


def main(new_path, old_path):
    new = lines(new_path, COLUMNS_FY2027)
    sections = []
    for ident, title, start, end in SECTIONS:
        i = next(n for n, t in enumerate(new) if t.startswith(start))
        j = next((n for n in range(i + 1, len(new)) if new[n].startswith(end)), len(new))
        body = [t for t in new[i + 1 : j] if t not in HEADING_TAILS]
        text = join(body)
        if ident == "I.B.13":  # the sample page ends inside the sentence that starts here
            text = text.split(" For the second")[0]
        sections.append({"id": ident, "title": title, "text": text})
    old = join(lines(old_path, COLUMNS_FY2025))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "guidelines_fy2027.json").write_text(json.dumps(sections, indent=1, ensure_ascii=False) + "\n")
    (OUT / "pages_fy2025.json").write_text(json.dumps({"text": old}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
