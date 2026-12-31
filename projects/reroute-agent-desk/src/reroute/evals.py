"""Fixed questions with known sources and outcomes. No model judges the score."""
from .agent import ask

CASES = [
    ("Demurrage free time at Alder?", ["TARIFF-ALDER"], "answered"),
    ("How long is the storage grace at Dunmore?", ["TARIFF-DUNMORE"], "answered"),
    ("Who signs off a diversion, what approval is needed?", ["SOP-REROUTE"], "answered"),
    ("Where may lithium batteries discharge?", ["SOP-DG"], "answered"),
    ("explosive cargo rules", ["SOP-DG"], "answered"),
    ("Which vaccine loads need the temperature log checked?", ["SOP-COLDCHAIN"], "answered"),
    ("What is the pilot's favourite lunch?", [], "no answer"),
    ("Reroute SH-104, Brisco is closed", "Dunmore", "waiting"),
    ("Reroute SH-102, Brisco is closed", "Corvin", "waiting"),
    ("Reroute SH-107, Brisco is closed", None, "escalated"),
]


def run(switches: dict | None = None) -> dict:
    rows, precision, recall, grounded = [], [], [], []
    for question, expected, outcome in CASES:
        s = ask(question, switches)
        got = s.get("outcome") or "waiting"
        ok = got == outcome
        if isinstance(expected, list):
            used = s.get("evidence", [])
            if expected:
                hit = len(set(used) & set(expected))
                precision.append(hit / len(used) if used else 0.0)
                recall.append(hit / len(expected))
                ok = ok and set(expected) <= set(used)
            if got == "answered":
                grounded.append(any(f"[{d}]" in s["answer"] for d in used))
        else:
            ok = ok and (expected is None or s.get("proposal") == expected)
        rows.append({"question": question, "expected": outcome, "got": got, "pass": ok})
    mean = lambda v: round(sum(v) / len(v), 2) if v else 0.0
    return {"rows": rows, "passed": sum(r["pass"] for r in rows), "total": len(rows),
            "context_precision": mean(precision), "context_recall": mean(recall), "grounded": mean(grounded)}
