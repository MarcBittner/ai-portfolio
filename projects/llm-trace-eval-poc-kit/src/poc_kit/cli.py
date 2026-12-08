"""CLI: `gate` exits 1 when the candidate is blocked; `report` writes or checks the stored report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import evaluate as ev
from .data import SYSTEMS, build_dataset

REPORT = Path(__file__).parent / "report.json"


def build_report() -> dict:
    traces = build_dataset()
    runs = {s: ev.run_eval([t for t in traces if t["system"] == s]) for s in SYSTEMS}
    cal = ev.run_eval(traces)["calibration"]
    out = {"judge_calibration": cal, "systems": {}}
    for s, r in runs.items():
        g = ev.gate(runs["v1"], r, cal)
        out["systems"][s] = {"overall": r["overall"], "slices": r["slices"], "gate": g["decision"],
                             "gate_reasons": g["reasons"]}
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="poc_kit")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate")
    g.add_argument("--candidate", default="v2", choices=sorted(SYSTEMS))
    r = sub.add_parser("report")
    r.add_argument("--write", action="store_true")
    r.add_argument("--check", action="store_true")
    a = p.parse_args(argv)
    rep = build_report()
    if a.cmd == "gate":
        s = rep["systems"][a.candidate]
        print(f"candidate {a.candidate}: gate {s['gate'].upper()}, pass rate {s['overall']['pass_rate']:.1%}, "
              f"judge kappa {rep['judge_calibration']['kappa']}")
        for x in s["gate_reasons"]:
            print(f"  - {x['kind']}: {x['slice'] or 'overall'} {x['baseline']} -> {x['candidate']}")
        return 0 if s["gate"] == "pass" else 1
    text = json.dumps(rep, indent=1, sort_keys=True) + "\n"
    if a.write:
        REPORT.write_text(text)
        print(f"wrote {REPORT}")
        return 0
    if a.check:
        same = REPORT.exists() and REPORT.read_text() == text
        print("stored report reproduced" if same else "stored report differs")
        return 0 if same else 1
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
