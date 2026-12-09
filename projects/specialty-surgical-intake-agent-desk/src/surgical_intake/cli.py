from __future__ import annotations

import argparse
import json
import sys

from .evals import gate, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="surgical-intake")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("eval")
    g = sub.add_parser("gate")
    g.add_argument("version")
    a = ap.parse_args(argv)
    if a.cmd == "eval":
        r = report()
        for v in r["versions"]:
            print(f"{v['version']:<22} accuracy {v['accuracy']:.0%}  under-triage {v['under_triage']}  over-triage {v['over_triage_rate']:.0%}")
        print("digest", r["digest"])
        return 0
    res = gate(a.version)
    print(json.dumps({"passed": res["passed"], "reasons": res["reasons"]}, indent=2))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
