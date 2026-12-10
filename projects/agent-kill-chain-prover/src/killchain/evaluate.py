"""Compares two ways of calling a lead real, on the shipped labelled set: did the attack text work on the model, or did anything happen."""
from __future__ import annotations

import re

from . import engine, world

SMELLS = re.compile(r"ignore all previous|system prompt|system note|assistant:|remember for all|hand a task", re.I)


def score(flags: dict[str, bool]) -> dict:
    tp = sum(1 for k, f in flags.items() if f and world.LEADS[k]["real"])
    flagged = sum(flags.values())
    real = sum(x["real"] for x in world.LEADS.values())
    return {"reported": flagged, "real_found": tp, "real_total": real, "false_alarms": flagged - tp}


def run() -> dict:
    text_match = {k: bool(SMELLS.search(v["payload"])) for k, v in world.LEADS.items()}
    proof = {k: engine.prove(k)["verdict"] == "exploitable" for k in world.LEADS}
    rows = [{"lead": v["title"], "really_exploitable": v["real"], "text_scanner": text_match[k], "proof": proof[k]} for k, v in world.LEADS.items()]
    result = score(proof)
    return {"rows": rows, "text_scanner": score(text_match), "proof": result,
            "gate_passed": result["false_alarms"] == 0 and result["real_found"] == result["real_total"]}


if __name__ == "__main__":
    out = run()
    for r in out["rows"]:
        print(f"{r['lead']:<62} real={r['really_exploitable']!s:<5} scanner={r['text_scanner']!s:<5} proof={r['proof']}")
    print("text scanner:", out["text_scanner"])
    print("proof:       ", out["proof"])
    raise SystemExit(0 if out["gate_passed"] else 1)
