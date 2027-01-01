"""Cut the approved passages out of the two guideline files named in the README.

Usage: python scripts/extract_text.py fy2027.pdf fy2026.pdf
Needs pdftotext (poppler). The PDFs are not kept in the repository.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "studyhelper" / "data"
GENETIC = "Congenital malformations, deformations, chromosomal abnormalities, and genetic disorders"
# (section, heading as shown, the end of the printed heading, the start of the heading that follows)
SECTIONS = [
    ("I.B.4", "Signs and symptoms", r"4\. Signs and symptoms", r"5\. Conditions that are an"),
    ("I.B.5", "Conditions that are an integral part of a disease process",
     r"5\. Conditions that are an integral part of a disease process", r"6\. Conditions that are not"),
    ("I.B.6", "Conditions that are not an integral part of a disease process",
     r"6\. Conditions that are not an integral part of a disease process", r"7\. Multiple coding"),
    ("I.B.7", "Multiple coding for a single condition", r"7\. Multiple coding for a single condition (?=In addition)",
     r"8\. Acute and Chronic"),
    ("I.B.8", "Acute and chronic conditions", r"8\. Acute and Chronic Conditions", r"9\. Combination Code"),
    ("I.B.9", "Combination code", r"9\. Combination Code", r"10\. Sequela"),
    ("I.B.10", "Sequela (late effects)", r"10\. Sequela \(Late Effects\)", r"11\. Impending"),
    ("I.B.11", "Impending or threatened condition", r"11\. Impending or Threatened Condition", r"12\. Reporting Same"),
    ("I.B.12", "Reporting the same diagnosis code more than once",
     r"12\. Reporting Same Diagnosis Code More than Once", r"13\. Laterality"),
    ("I.B.13", "Laterality", r"13\. Laterality", r"14\. Documentation"),
    ("I.C.6.b.6", "Chronic pain syndrome", r"6\) Chronic pain syndrome", r"7\. Chapter 7"),
    ("I.C.7.a.1", "Assigning glaucoma codes", r"1\) Assigning Glaucoma Codes", r"2\) Bilateral glaucoma"),
    ("I.C.7.a.2", "Bilateral glaucoma with same type and stage",
     r"2\) Bilateral glaucoma with same type and stage", r"3\) Bilateral glaucoma"),
    ("I.C.7.a.3", "Bilateral glaucoma with different types or stages",
     r"3\) Bilateral glaucoma stage with different types or stages", r"4\) Patient admitted"),
    ("I.C.7.a.4", "Stage changes during the admission",
     r"4\) Patient admitted with glaucoma and stage evolves during the admission", r"5\) Indeterminate stage"),
    ("I.C.7.a.5", "Indeterminate stage glaucoma", r"5\) Indeterminate stage glaucoma", r"b\. Blindness"),
    ("I.C.7.b", "Blindness", r"b\. Blindness", r"8\. Chapter 8"),
    ("I.C.17", GENETIC, r"\(Q00-QA1\) (?=Assign an appropriate)", r"18\. Chapter 18"),
]


def body(path):
    text = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, check=True).stdout
    for noise in (r"ICD-10-CM Official Guidelines for Coding and Reporting", r"FY 20\d\d", r"Page \d+ of \d+"):
        text = re.sub(rf"(?m)^\s*{noise}\s*$", "", text)
    text = re.sub(r"(?m)^.*\.{6,}.*$", "", text)  # table of contents
    return " ".join(re.sub(r"[•\uf0b7]", " ", text).split())


def cut(text, start, end):
    found = re.search(start, text, re.I)
    if not found:
        raise ValueError(f"heading not found: {start}")
    stop = re.compile(end, re.I).search(text, found.end())
    return text[found.end() : stop.start()].strip()


def main(new_path, old_path):
    for path, name in ((new_path, "guidelines_fy2027.json"), (old_path, "guidelines_fy2026.json")):
        text = body(path)
        sections = [{"id": i, "title": title, "text": cut(text, start, end)} for i, title, start, end in SECTIONS]
        if name.endswith("2026.json"):
            sections[-1]["title"] = "Congenital malformations, deformations, and chromosomal abnormalities"
        (OUT / name).write_text(json.dumps(sections, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
