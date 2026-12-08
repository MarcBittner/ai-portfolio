"""Offline eval: root-cause accuracy on seeded incidents, verdict accuracy on labelled change requests, rollback round trips.

    python -m netchange.evaluate [--write]   exits 1 when the regression gate fails
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import change as ch
from . import fabric as fb
from . import plan as pl
from . import triage as tg


def _refs_resolve(refs: list[str], case: dict | None = None) -> bool:
    return all((tg.resolve(case, r) if case else fb.resolve_ref(r)) for r in refs)


def run() -> dict:
    per_class: dict[str, dict] = {}
    rows = []
    for case in tg.CASES.values():
        res = tg.investigate(case)
        ok = res["cause"] == case["label"]
        no_action_ok = (res["action"] is None) == (case["label"] in ("noise", "expected_maintenance"))
        evid = bool(res["evidence"]) and _refs_resolve(res["evidence"], case) and all(_refs_resolve(h["evidence"], case) for h in res["hypotheses"])
        pc = per_class.setdefault(case["label"], {"cases": 0, "correct": 0, "action_ok": 0, "evidence_ok": 0})
        pc["cases"] += 1
        pc["correct"] += ok
        pc["action_ok"] += no_action_ok
        pc["evidence_ok"] += evid
        rows.append({"case": case["id"], "expected": case["label"], "got": res["cause"], "ok": ok and no_action_ok and evid})
    changes = []
    for cr in ch.SEEDED:
        a = ch.assess(cr)
        changes.append({"id": cr["id"], "title": cr["title"], "expected": cr["expect"], "got": a["verdict"], "ok": a["verdict"] == cr["expect"],
                        "rollback_ok": pl.roundtrip_ok(a["change"]), "evidence_ok": _refs_resolve(a["evidence"])})
    sug = ch.assess(next(c for c in ch.SEEDED if c["id"] == "CR-102"))["suggested_window"]
    loop = bool(sug) and ch.assess({**next(c for c in ch.SEEDED if c["id"] == "CR-102"), "start": sug["start"]})["verdict"] != ch.REJECT
    roll = ch.assess(next(c for c in ch.SEEDED if c["id"] == "CR-104"))["alternative"]
    extra = [{"name": "suggested window for CR-102 turns the reject into an approval", "ok": loop},
             {"name": "rolling alternative for CR-104 is accepted step by step", "ok": bool(roll and roll["ok"])}]
    passed = all(r["ok"] for r in rows) and all(c["ok"] and c["rollback_ok"] and c["evidence_ok"] for c in changes) and all(e["ok"] for e in extra)
    return {"triage": {"classes": per_class, "rows": rows, "accuracy": f"{sum(r['ok'] for r in rows)}/{len(rows)}"},
            "changes": changes, "checks": extra, "gate": "PASS" if passed else "FAIL", "offline": True}


def report(r: dict) -> str:
    out = ["# Eval report", "", "Offline and deterministic: no model is called. Regenerate with `python -m netchange.evaluate --write`.", "",
           f"Gate: **{r['gate']}**", "", "## Incident triage", "", "| cause | cases | correct | no-action rule | evidence resolves |", "|---|---|---|---|---|"]
    out += [f"| {k} | {v['cases']} | {v['correct']} | {v['action_ok']} | {v['evidence_ok']} |" for k, v in r["triage"]["classes"].items()]
    out += ["", "## Change requests", "", "| id | change | expected | got | rollback | evidence |", "|---|---|---|---|---|---|"]
    out += [f"| {c['id']} | {c['title']} | {c['expected']} | {c['got']} | {'ok' if c['rollback_ok'] else 'FAIL'} | {'ok' if c['evidence_ok'] else 'FAIL'} |" for c in r["changes"]]
    out += ["", "## Closed-loop checks", ""] + [f"- {'ok' if e['ok'] else 'FAIL'}: {e['name']}" for e in r["checks"]]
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
