"""Labelled reports scored on the rules path. Per class, with a gate."""

from __future__ import annotations

from . import extract

CASES = [
    ("loss", "Press stops 6 hours a week waiting on maintenance.", "downtime"),
    ("loss", "Line down twice a week after a breakdown, 5 hours a week.", "downtime"),
    ("loss", "Paint changeover takes 90 minutes per color change, 10 changes a week.", "changeover"),
    ("loss", "Die change setup sheets are in a binder.", "changeover"),
    ("loss", "We scrap 40 brackets a month, the offset is wrong.", "quality"),
    ("loss", "Rework on welds is up, defect rate is rising.", "quality"),
    ("loss", "We cannot trace which lot went into a failed pack.", "traceability"),
    ("loss", "Recall drill needs genealogy for every serial.", "traceability"),
    ("loss", "Operators retype results into a spreadsheet, 12 hours a week.", "manual_entry"),
    ("loss", "Weld wire stock runs out and inventory is wrong.", "material"),
    ("loss", "Parts shortage at the paint booth.", "material"),
    ("none", "Cafeteria menu board is hard to read.", None),
    ("none", "Please repaint the parking lot.", None),
    ("none", "The break room needs new chairs.", None),
    ("hours", "Roughly 12 hours a week retyping results.", 12.0),
    ("hours", "Changeover takes 60 minutes per color change, 6 changes a week.", 6.0),
    ("hours", "3 hours of line stoppage a week.", 3.0),
    ("hours", "Operators complain about it a lot.", None),
    ("scope", "Replace the whole plant scheduling system from scratch.", "whole-plant"),
    ("scope", "Add a barcode scan at press 4.", "single-process"),
]
GATE = 0.9


def run() -> dict:
    classes: dict[str, dict] = {}
    misses = []
    for cls, text, want in CASES:
        f = extract.by_rules(text)
        got = {"loss": f["loss"], "none": f["loss"], "hours": f["hours_per_week"], "scope": f["scope"]}[cls]
        ok = got == want
        c = classes.setdefault(cls, {"total": 0, "passed": 0})
        c["total"] += 1
        c["passed"] += ok
        if not ok:
            misses.append({"class": cls, "text": text, "want": want, "got": got})
    for c in classes.values():
        c["rate"] = c["passed"] / c["total"]
    return {"classes": classes, "gate": GATE, "gate_ok": all(c["rate"] >= GATE for c in classes.values()), "misses": misses}
