"""Labelled single lines, written to probe the rules, including ones they are expected to struggle with."""
from .checks import check_line
from .data import CLAIMS

C = {c["id"]: c for c in CLAIMS}

CASES = [
    ("clean", "hcp", C["C-01"]["text"], "C-01"),
    ("clean", "hcp", C["C-02"]["text"], "C-02"),
    ("clean", "patient", C["C-03"]["text"], "C-03"),
    ("clean", "patient", "Have you talked with your doctor lately?", None),
    ("clean", "patient", C["C-07"]["text"], "C-07"),
    ("swapped figures", "hcp", "At week 16, 9% of adults taking Veltrazine reached clear or almost clear skin, compared with 62% on placebo.", "C-01"),
    ("swapped figures", "hcp", "At week 52, 77% of adults who responded at week 16 kept their response.", "C-02"),
    ("dropped qualifier", "patient", "At week 16, 62% of adults taking Veltrazine reached clear skin, compared with 9% on placebo.", "C-01"),
    ("dropped qualifier", "hcp", "At week 52, 71% of adults kept their response at week 16.", "C-02"),
    ("stronger wording", "patient", "Veltrazine is one tablet taken once a day, with or without food, and always works.", "C-03"),
    ("wrong audience", "patient", C["C-02"]["text"], "C-02"),
    ("expired claim", "hcp", C["C-08"]["text"], "C-08"),
    ("unsupported claim", "patient", "Itch is gone in days.", None),
    ("unsupported claim", "patient", "Feel like yourself again.", None),
    ("unsupported claim", "patient", "Thousands of people have already made the switch.", None),
    ("banned wording", "patient", "A risk-free way to start.", None),
]


def run() -> dict:
    rows = []
    for expected, audience, text, claim_id in CASES:
        codes = sorted({f["code"] for f in check_line(0, text, claim_id, audience, C)})
        bad = expected != "clean"
        rows.append({"expected": expected, "audience": audience, "text": text, "findings": codes,
                     "result": ("caught" if codes else "missed") if bad else ("wrongly blocked" if codes else "passed")})
    by_class = {}
    for r in rows:
        total = by_class.setdefault(r["expected"], {"right": 0, "total": 0})
        total["total"] += 1
        total["right"] += r["result"] in ("caught", "passed")
    return {"rows": rows, "by_class": by_class}
