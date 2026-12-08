"""Labelled runbooks and review drafts. The cases are written to the tier rules: they guard the
extraction and the gate against regressions, they do not measure a model."""
from __future__ import annotations

from . import offer, review
from .samples import SAMPLES

TIER_CASES = [(s["text"], t) for s, t in zip(SAMPLES, ["Bronze", "Silver", "Gold", None, "Bronze"], strict=True)] + [
    ("Backups run hourly. Restore within 2 hours. Retained for 365 days. Restore tests run every 90 days. "
     "Immutable copies replicate to a secondary region. Isolated recovery environment for clean restores.", "Gold"),
    ("Backups run every 4 hours. Restore within 8 hours. Retained for 90 days. Restore tests quarterly. "
     "Not immutable. Replicated to a second region.", "Bronze"),
    ("Backups run every 4 hours. Restore within 8 hours. Retained for 90 days, immutable, replicated to a second region. "
     "Restore tests every 365 days.", "Bronze"),
]
GATE_CASES = [
    ("The Silver tier backs up every 4 hours and restores within 8 hours.", True),
    ("We guarantee zero data loss.", False),
    ("Restores complete within 3 hours.", False),
    ("This service gives 100% protection.", False),
    ("It is certified for every framework.", False),
    ("Backups are kept for 90 days.", True),
]
PROFILE = {"front_tb": 40, "workloads": 120}


def run() -> dict:
    rows, ok = [], 0
    for text, exp in TIER_CASES:
        got = offer.build(text, PROFILE)["classification"]["tier"]
        ok += got == exp
        rows.append({"kind": "tier", "case": text[:70], "expected": exp, "got": got, "pass": got == exp})
    ref = offer.build(SAMPLES[1]["text"], PROFILE)
    allowed = offer.allowed_numbers(ref)
    g_ok = 0
    for text, exp in GATE_CASES:
        got = review.check(text, allowed)["passed"]
        g_ok += got == exp
        rows.append({"kind": "gate", "case": text, "expected": exp, "got": got, "pass": got == exp})
    return {"tier_accuracy": round(ok / len(TIER_CASES), 3), "gate_accuracy": round(g_ok / len(GATE_CASES), 3),
            "n_tier": len(TIER_CASES), "n_gate": len(GATE_CASES), "rows": rows}


if __name__ == "__main__":
    out = run()
    for r in out["rows"]:
        print("PASS" if r["pass"] else "FAIL", r["kind"], r["case"][:60], "" if r["pass"] else (r["expected"], r["got"]))
    raise SystemExit(0 if all(r["pass"] for r in out["rows"]) else 1)
