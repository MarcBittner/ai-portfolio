"""Count both mistakes on firm B, for each of the three choices, and save the figures the page shows.

    python tools/score.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from leavercheck import check, files  # noqa: E402

OUT = ROOT / "src/leavercheck/static/score.json"


def score() -> dict:
    answers = json.loads((ROOT / "tools/answers_b.json").read_text())
    leavers = {(a["app"], a["row"]): a for a in answers["leaver_accounts"] if a["truth"] == "leaver"}
    outlived = {k for k, a in leavers.items() if a["result"] in ("open", "late")}
    bundle = files.load(ROOT / "tools/firm_b")
    choices = []
    for level in (1, 2, 3):
        result = check.run(bundle, level)
        findings = [f for p in result["people"] for f in p["findings"]]
        named = {(f["app"], f["row"]): f["result"] for f in findings if f["result"] != "ask"}
        asked = {(f["app"], f["row"]) for f in findings if f["result"] == "ask"}
        found = {k for k in outlived if named.get(k) in ("open", "late")}
        choices.append({
            "level": level, "found": len(found), "asked_of_those": len(outlived & asked),
            "missed": len(outlived - found - asked), "wrongly_named": len(set(named) - set(leavers)),
            "to_a_person": len(asked),
        })
    return {"accounts": answers["accounts"], "outlived": len(outlived), "choices": choices}


if __name__ == "__main__":
    OUT.write_text(json.dumps(score(), indent=1) + "\n")
    print(OUT.read_text())
