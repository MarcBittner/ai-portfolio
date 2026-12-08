"""Offline eval: extraction against labelled notes, validator detection against planted defects, sizing against hand calculations.

    python -m sizer.evaluate [--write]   exits 1 when the regression gate fails
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import data, design, discover

LABELLED_NOTES = [
    ("Auditors want 802.1X on every port by Q3.", {"dot1x"}),
    ("The printers cannot do 802.1X.", {"dot1x", "mab"}),
    ("Visitors use one shared password.", {"guest"}),
    ("We bought 60 desk phones last year.", {"voice"}),
    ("Pickers roam with handhelds all day.", {"roaming"}),
    ("We run two internet circuits, one per carrier.", {"dual_wan"}),
    ("Can we pay by subscription, one bill?", {"subscription"}),
    ("The lobby has a nice view of the lake.", set()),
    ("Lunch is at noon on Fridays.", set()),
    ("36 PoE cameras cover the dock.", {"cameras"}),
]
SIZING = [("hq-1", 5), ("hq-2", 8), ("hq-3", 5), ("dc-w", 9), ("dc-c", 2), ("lake-1", 6), ("river-1", 5)]
DEFECTS = {"ports": "ports", "poe": "poe", "aps": "aps", "uplink": "uplinks", "vni": "vni", "overlap": "addressing", "radius": "dot1x", "render": "vni"}
BASELINE_BLOCKED = {"bluff-street": {"addressing"}}


def _failed(d: dict) -> set[str]:
    return {k["id"] for k in d["checks"] if k["status"] == "fail"}


def run() -> dict:
    ext = []
    for text, want in LABELLED_NOTES:
        got = discover.flags([text]) | {i["id"] for i in discover.extract([text])["feedback"]}
        got &= {"dot1x", "mab", "guest", "voice", "roaming", "dual_wan", "subscription", "cameras"}
        ext.append({"note": text, "expected": sorted(want), "got": sorted(got), "ok": got == want})
    base = []
    for cid in data.CUSTOMERS:
        d = design.build(cid)
        want = BASELINE_BLOCKED.get(cid, set())
        base.append({"customer": cid, "expected": sorted(want), "got": sorted(_failed(d)), "ok": _failed(d) == want and (d["status"] == "ready") == (not want)})
    fixed = design.build("bluff-street", renumber=design.build("bluff-street")["fixes"][0]["apply"]["renumber"])
    closed_loop = fixed["status"] == "ready"
    per_check: dict[str, dict] = {}
    rows = []
    for cid in data.CUSTOMERS:
        clean = _failed(design.build(cid))
        for inject, check in DEFECTS.items():
            if inject == "radius" and "dot1x" not in discover.flags(data.CUSTOMERS[cid]["notes"]):
                continue
            got = _failed(design.build(cid, inject=inject))
            hit = check in got
            false_alarm = got - clean - {check}
            pc = per_check.setdefault(check, {"planted": 0, "detected": 0, "false_alarms": 0})
            pc["planted"] += 1
            pc["detected"] += hit
            pc["false_alarms"] += bool(false_alarm)
            rows.append({"customer": cid, "defect": inject, "expected": check, "got": sorted(got), "ok": hit and not false_alarm})
    sizing = []
    designs = {cid: design.build(cid) for cid in data.CUSTOMERS}
    for fid, want in SIZING:
        got = next(f["aps"] for d in designs.values() for f in d["floors"] if f["floor"] == fid)
        sizing.append({"floor": fid, "expected_aps": want, "got": got, "ok": got == want})
    gate = all(r["ok"] for r in ext + base + rows + sizing) and closed_loop
    return {"extraction": {"rows": ext, "accuracy": f"{sum(r['ok'] for r in ext)}/{len(ext)}"}, "baseline": base,
            "validators": {"per_check": per_check, "rows": rows, "accuracy": f"{sum(r['ok'] for r in rows)}/{len(rows)}"}, "sizing": sizing,
            "closed_loop": {"name": "applying the renumber fix turns the blocked clinic design ready", "ok": closed_loop},
            "gate": "PASS" if gate else "FAIL", "offline": True}


def report(r: dict) -> str:
    out = ["# Eval report", "", "Offline and deterministic: no model is called. Regenerate with `python -m sizer.evaluate --write`.", "", f"Gate: **{r['gate']}**", "",
           f"## Requirement extraction ({r['extraction']['accuracy']})", "", "| note | expected | got |", "|---|---|---|"]
    out += [f"| {x['note']} | {', '.join(x['expected']) or '-'} | {', '.join(x['got']) or '-'}{'' if x['ok'] else ' FAIL'} |" for x in r["extraction"]["rows"]]
    out += ["", "## Clean designs", "", "| customer | expected failures | got |", "|---|---|---|"]
    out += [f"| {x['customer']} | {', '.join(x['expected']) or 'none'} | {', '.join(x['got']) or 'none'}{'' if x['ok'] else ' FAIL'} |" for x in r["baseline"]]
    out += ["", f"## Validators on planted defects ({r['validators']['accuracy']})", "", "| check | planted | detected | false alarms |", "|---|---|---|---|"]
    out += [f"| {k} | {v['planted']} | {v['detected']} | {v['false_alarms']} |" for k, v in r["validators"]["per_check"].items()]
    out += ["", "## Sizing against hand calculation", "", "| floor | expected APs | got |", "|---|---|---|"]
    out += [f"| {x['floor']} | {x['expected_aps']} | {x['got']}{'' if x['ok'] else ' FAIL'} |" for x in r["sizing"]]
    out += ["", f"- {'ok' if r['closed_loop']['ok'] else 'FAIL'}: {r['closed_loop']['name']}"]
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
