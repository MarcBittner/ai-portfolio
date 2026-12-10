"""Labelled eval: field statuses and values per mission, plus wrong proposals the verifier must reject."""

from __future__ import annotations

import sys

from mreq.data import MISSIONS
from mreq.design import size
from mreq.extract import Rejected, extract, verify_claim

F = ("payload_mass_kg", "payload_power_w", "pointing_deg", "data_gb_per_day", "orbit_altitude_km", "design_life_years")
# hand labels, in F order: a number means confirmed with that value
LABELS = {
    "wildfire": ("conflict", "unclear", 0.1, 40, 550, 3),
    "rf-survey": (7, 22, 1.0, 6, 500, 2),
    "early-inquiry": ("unclear", "missing", "missing", "missing", "unclear", "missing"),
}

BAD_PROPOSALS = [
    {"id": "invented", "title": "A quote that is in no document", "mission": "wildfire",
     "claim": {"field": "payload_power_w", "value": 40, "doc": "payload-icd", "quote": "Orbit average power draw is 40 W."}},
    {"id": "wrong-number", "title": "A real quote with a different number", "mission": "wildfire",
     "claim": {"field": "payload_mass_kg", "value": 20, "doc": "payload-icd", "quote": "Instrument mass including harness: 21.5 kg."}},
    {"id": "wrong-doc", "title": "A real quote credited to the wrong document", "mission": "wildfire",
     "claim": {"field": "payload_mass_kg", "value": 18, "doc": "payload-icd", "quote": "The thermal imager has a mass of 18 kg."}},
    {"id": "peak-as-average", "title": "Peak power passed off as orbit average", "mission": "wildfire",
     "claim": {"field": "payload_power_w", "value": 90, "doc": "payload-icd", "quote": "Peak power during calibration: 90 W."}},
]


def try_bad(bad: dict) -> dict:
    docs = next(m for m in MISSIONS if m["id"] == bad["mission"])["docs"]
    try:
        verify_claim(docs, bad["claim"])
    except Rejected as exc:
        return {"id": bad["id"], "title": bad["title"], "accepted": False, "reason": str(exc)}
    return {"id": bad["id"], "title": bad["title"], "accepted": True, "reason": ""}


def run() -> dict:
    rows = []
    for m in MISSIONS:
        got = extract(m["docs"])
        for key, want in zip(F, LABELS[m["id"]], strict=True):
            g = got[key]
            kind = want if isinstance(want, str) else "confirmed"
            have = f"{g['value']:g}" if g["status"] == "confirmed" else g["status"]
            expect = want if isinstance(want, str) else f"{want:g}"
            rows.append({"kind": kind, "id": f"{m['id']} / {g['label']}", "want": expect, "got": have, "ok": have == expect})
    for bad in BAD_PROPOSALS:
        got = "accepted" if try_bad(bad)["accepted"] else "rejected"
        rows.append({"kind": "wrong proposal", "id": bad["id"], "want": "rejected", "got": got, "ok": got == "rejected"})
    values = {"payload_mass_kg": 21.5, "payload_power_w": 45, "pointing_deg": 0.1, "data_gb_per_day": 40,
              "orbit_altitude_km": 550, "design_life_years": 3}
    chosen = size(values)["chosen"]
    rows.append({"kind": "sizing", "id": "wildfire, settled values", "want": "medium", "got": str(chosen), "ok": chosen == "medium"})
    classes = {}
    for r in rows:
        c = classes.setdefault(r["kind"], [0, 0])
        c[0] += r["ok"]
        c[1] += 1
    passed = sum(r["ok"] for r in rows)
    return {"rows": rows, "classes": classes, "passed": passed, "total": len(rows), "gate": passed == len(rows)}


if __name__ == "__main__":
    result = run()
    for r in result["rows"]:
        print(f"{'ok ' if r['ok'] else 'BAD'} {r['kind']:15} {r['id']:45} want {r['want']:10} got {r['got']}")
    for kind, (ok, n) in result["classes"].items():
        print(f"{kind}: {ok}/{n}")
    sys.exit(0 if result["gate"] else 1)
