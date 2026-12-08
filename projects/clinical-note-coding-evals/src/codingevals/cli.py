"""codingevals eval <version> | gate <candidate> | report [--write|--check]. Exits 1 when a gate or check fails."""
from __future__ import annotations

import argparse
import json
import sys

from . import service
from .extract import PRODUCTION_DEFAULT, VERSIONS


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="codingevals")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("eval")
    e.add_argument("version", choices=list(VERSIONS))
    g = sub.add_parser("gate")
    g.add_argument("candidate", choices=list(VERSIONS))
    g.add_argument("--baseline", default=PRODUCTION_DEFAULT, choices=list(VERSIONS))
    r = sub.add_parser("report")
    r.add_argument("--write", action="store_true")
    r.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "eval":
        rep = service.report(a.version, include_added=False)
        o = rep["overall"]
        print(f"{a.version}: F1 {o['f1']:.3f} (P {o['precision']:.3f} R {o['recall']:.3f}) on {rep['cases']} cases; "
              f"revenue captured {rep['revenue']['capture_rate']:.1%}, billed-but-unsupported ${rep['revenue']['compliance_exposure']}")
        for sl, v in rep["per_slice"].items():
            print(f"  {sl:17s} F1 {v['f1']:.3f}  exact {v['cases_exact']}/{v['cases']}")
        return 0
    if a.cmd == "gate":
        out = service.run_gate(a.candidate, a.baseline, include_added=False)
        for c in out["checks"]:
            print(f"  [{'pass' if c['pass'] else 'FAIL'}] {c['name']}: {c['detail']}")
        print(f"gate {a.candidate} vs {a.baseline}: {'PASS' if out['pass'] else 'BLOCKED, failing slices: ' + ', '.join(out['failing_slices'])}")
        return 0 if out["pass"] else 1
    if a.write:
        service.STORED.write_text(json.dumps(service.stored_report(), indent=1, sort_keys=True) + "\n")
        print(f"wrote {service.STORED}")
        return 0
    res = service.stored_check()
    print("matches stored report" if res["matches"] else "DIFFERS from stored report")
    return 0 if res["matches"] else 1


if __name__ == "__main__":
    sys.exit(main())
