from __future__ import annotations

from .extract import HIST, NEG, PLAN, family_of

HINTS = {
    "declined-coded": "Add 'do not code procedures the patient declined or deferred' and a negation validator.",
    "planned-coded": "Add 'code only what was performed today; recommended or scheduled work is not billable'.",
    "history-coded": "Add 'ignore prior and existing work noted from history'.",
    "variant-srp": "Count the teeth named for the quadrant: 1-3 is D4342, 4 or more is D4341.",
    "variant-composite": "Count the surfaces named: one, two or three decide the code.",
    "variant-exam": "Decide periodic, limited or comprehensive from the wording of the evaluation.",
    "variant-extraction": "Impacted, flap or bone removal means surgical, not simple.",
    "held-by-validator": "The model proposed a combination the rules reject; fix the prompt so the pair is not produced.",
    "missed": "The note names the procedure but no code was produced; add an example to the prompt.",
}
LABELS = {
    "declined-coded": "Declined or deferred work billed as done",
    "planned-coded": "Recommended or scheduled work billed as done",
    "history-coded": "Past work from the chart billed again",
    "variant-srp": "Root planing: wrong tooth-count code",
    "variant-composite": "Composite: wrong surface-count code",
    "variant-exam": "Evaluation: wrong type",
    "variant-extraction": "Extraction: simple versus surgical",
    "held-by-validator": "Codes held by an exclusivity rule",
    "missed": "Procedure present, code missing",
}


def clusters(report: dict) -> list[dict]:
    out: dict[str, dict] = {}

    def put(key: str, r: dict, code: str) -> None:
        c = out.setdefault(key, {"id": key, "label": LABELS[key.split(":")[0]], "hint": HINTS[key.split(":")[0]],
                                 "cases": [], "codes": set(), "slices": set()})
        if r["id"] not in c["cases"]:
            c["cases"].append(r["id"])
        c["codes"].add(code)
        c["slices"].add(r["slice"])

    for r in report["results"]:
        covered = set()
        for p in r["predicted"]:
            if p["correct"]:
                continue
            s = p["sentence"]
            fam = family_of(p["code"])
            miss = [g for g in r["fn"] if family_of(g) == fam]
            if NEG.search(s):
                put("declined-coded", r, p["code"])
            elif PLAN.search(s):
                put("planned-coded", r, p["code"])
            elif HIST.search(s):
                put("history-coded", r, p["code"])
            elif miss:
                put(f"variant-{fam}" if fam in ("srp", "composite", "exam", "extraction") else "missed", r, p["code"])
                covered.update(miss)
        for g in r["fn"]:
            if g in covered:
                continue
            put("held-by-validator" if g in r["held_codes"] else "missed", r, g)
    return sorted(({**c, "codes": sorted(c["codes"]), "slices": sorted(c["slices"]), "count": len(c["cases"])}
                   for c in out.values()), key=lambda c: (-c["count"], c["id"]))
