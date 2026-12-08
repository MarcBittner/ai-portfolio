"""Offline eval: diagnosis accuracy per cause, ranking invariants, and how many corrupted design-doc drafts the citation checker rejects.

    python -m stratadv.evaluate [--write]   exits 1 when the regression gate fails
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import analysis as an
from . import llm
from . import roadmap as rm
from . import triage as tg

PRESET_TOP = {"finance": {"rightsize", "spot", "commit"}, "reliability": {"upgrade", "slo"}, "security": {"identity"}}


def corrupted_drafts(fs: list[dict]) -> list[tuple[str, str]]:
    good = rm.template(rm.rank(rm.PRESETS["balanced"]), fs)
    return [
        ("invented number", "Right-size first, it saves 99999 USD per month [F1]."),
        ("unknown fact id", "Do the upgrade first [F9]."),
        ("no citation", "Start with right-sizing because it is cheap."),
        ("number from another fact", "Start with the upgrade [F1]. The freeze covers 77 tenants [F4]."),
        ("empty", ""),
        ("too long", ("Start here [F1]. " * 60)),
        ("one uncited sentence", good + " This is obviously the right call."),
        ("cites a fact but changes its number", "Right-size saves 1 USD per month [F2]."),
    ]


def run() -> dict:
    per: dict[str, dict] = {}
    rows = []
    for case in tg.CASES.values():
        res = tg.investigate(case)
        ok = res["cause"] == case["label"]
        resolves = all(tg.resolve(case, r) for r in res["evidence"]) and all(tg.resolve(case, r) for h in res["hypotheses"] for r in h["evidence"])
        action_ok = (res["action"] is None) == (case["label"] == "expected_maintenance")
        pc = per.setdefault(case["label"], {"cases": 0, "correct": 0, "action_ok": 0, "evidence_ok": 0})
        pc["cases"] += 1
        pc["correct"] += ok
        pc["action_ok"] += action_ok
        pc["evidence_ok"] += resolves
        rows.append({"case": case["id"], "expected": case["label"], "got": res["cause"], "ok": ok and action_ok and resolves})
    ranks = {}
    for name, w in rm.PRESETS.items():
        r = rm.rank(w)
        ranks[name] = [i["id"] for i in r]
    inv = [
        {"name": "commitment is never ranked before right-sizing and spot", "ok": all(v.index("commit") > max(v.index("rightsize"), v.index("spot")) for v in ranks.values())},
        {"name": "finance weights put a cost lever first", "ok": ranks["finance"][0] in PRESET_TOP["finance"]},
        {"name": "reliability weights put upgrade or SLO first", "ok": ranks["reliability"][0] in PRESET_TOP["reliability"]},
        {"name": "security weights put workload identity first", "ok": ranks["security"][0] in PRESET_TOP["security"]},
        {"name": "every wave on a cluster with an exhausted budget is held", "ok": all(w["gate"] == "hold" for w in an.upgrades()["waves"] if "freeze" in w["reason"]) and any(w["gate"] == "hold" for w in an.upgrades()["waves"])},
    ]
    fs = rm.facts(rm.rank(rm.PRESETS["balanced"]))
    checker = [{"name": n, "rejected": bool(llm.check_cited(t, fs))} for n, t in corrupted_drafts(fs)]
    checker.append({"name": "the deterministic template passes its own checker", "rejected": not llm.check_cited(rm.template(rm.rank(rm.PRESETS["balanced"]), fs), fs)})
    passed = all(r["ok"] for r in rows) and all(i["ok"] for i in inv) and all(c["rejected"] for c in checker)
    return {"triage": {"classes": per, "rows": rows, "accuracy": f"{sum(r['ok'] for r in rows)}/{len(rows)}"}, "invariants": inv,
            "checker": checker, "gate": "PASS" if passed else "FAIL", "offline": True}


def report(r: dict) -> str:
    out = ["# Eval report", "", "Offline and deterministic: no model is called. Regenerate with `python -m stratadv.evaluate --write`.", "",
           f"Gate: **{r['gate']}**", "", "## Incident diagnosis", "", "| cause | cases | correct | action rule | evidence resolves |", "|---|---|---|---|---|"]
    out += [f"| {k} | {v['cases']} | {v['correct']} | {v['action_ok']} | {v['evidence_ok']} |" for k, v in r["triage"]["classes"].items()]
    out += ["", "## Roadmap invariants", ""] + [f"- {'ok' if i['ok'] else 'FAIL'}: {i['name']}" for i in r["invariants"]]
    out += ["", "## Design-doc citation checker (should reject every corrupted draft and accept the template)", ""]
    out += [f"- {'ok' if c['rejected'] else 'FAIL'}: {c['name']}" for c in r["checker"]]
    return "\n".join(out) + "\n"


def main() -> int:
    r = run()
    text = report(r)
    print(text)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    return 0 if r["gate"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
