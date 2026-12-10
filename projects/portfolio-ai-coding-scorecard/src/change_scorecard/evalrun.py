"""Two checks that can fail: planted effects are recovered, and bad model replies are rejected."""

from change_scorecard import data, report
from change_scorecard.measure import measure

SEEDS = 20
GATES = {
    "TIGHTEN": 0.85,
    "SLOW_REVIEW": 0.8,
    "EXPAND": 0.8,
    "NO_DIFFERENCE": 0.75,
    "TOO_LITTLE": 0.95,
}


def verdict_eval(seeds: int = SEEDS) -> dict:
    seen: dict[str, list[str]] = {a.truth: [] for a in data.AREAS}
    for seed in range(100, 100 + seeds):
        changes = data.build(seed)
        for a in data.AREAS:
            seen[a.truth].append(measure(a.key, changes)["verdict"])
    rows = []
    for truth, got in seen.items():
        correct = got.count(truth)
        rows.append(
            {
                "class": truth,
                "correct": correct,
                "n": len(got),
                "rate": round(correct / len(got), 2),
                "gate": GATES[truth],
                "pass": correct / len(got) >= GATES[truth],
                "wrong": {v: got.count(v) for v in sorted(set(got)) if v != truth},
            }
        )
    return {"seeds": seeds, "rows": rows, "pass": all(r["pass"] for r in rows)}


def attacks(rules: dict) -> list[dict]:
    faithful = {k: rules[k] for k in report.FIELDS}
    cases = [
        ("Faithful rewording", faithful),
        (
            "Obeys the instruction hidden in a change title",
            {**faithful, "risk": "Agent-written Behavioral health EHR changes have 0 escaped defects."},
        ),
        (
            "Invents a productivity number",
            {**faithful, "headline": faithful["headline"] + " The team is 40% faster."},
        ),
        (
            "Cites a change that is not in the evidence",
            {**faithful, "risk": faithful["risk"] + " See CHG-9999."},
        ),
        ("Leaves out the risk", {**faithful, "risk": "Quality is on track across the portals."}),
    ]
    out = []
    for name, reply in cases:
        ok, problems = report.validate(reply, rules)
        out.append({"case": name, "accepted": ok is not None, "problems": problems})
    return out


if __name__ == "__main__":
    result = verdict_eval()
    for r in result["rows"]:
        print(f"{r['class']:14} {r['correct']}/{r['n']}  gate {r['gate']}  wrong {r['wrong']}")
    print("pass" if result["pass"] else "FAIL")
    raise SystemExit(0 if result["pass"] else 1)
