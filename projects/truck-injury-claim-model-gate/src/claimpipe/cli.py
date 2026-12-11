"""The same gates as pipeline stages: exit 1 stops the job."""

from __future__ import annotations

import argparse
import json
import sys

from .pipeline import canary_gate, eval_gate, scan_gate
from .releases import RELEASES


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="claimpipe")
    ap.add_argument("gate", choices=["scan", "eval", "canary"])
    ap.add_argument("--release", default="good", choices=list(RELEASES))
    ap.add_argument("--plan", help="output of `terraform show -json` (scan only)")
    a = ap.parse_args(argv)
    rel = RELEASES[a.release]
    if a.gate == "scan":
        if a.plan:
            with open(a.plan) as fh:
                res = scan_gate(json.load(fh))
        else:
            res = scan_gate(rel["plan"])
    elif a.gate == "eval":
        res = eval_gate(rel["version"], rel["baseline"])
    else:
        res = canary_gate(rel["canary"])
    print(f"{res['name']}: {'PASS' if res['passed'] else 'FAIL'}")
    for finding in res["findings"]:
        print(f"  {finding}")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
