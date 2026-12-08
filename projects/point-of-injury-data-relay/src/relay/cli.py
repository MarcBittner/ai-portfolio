from __future__ import annotations

import argparse
import json
import sys

from . import evalrun


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="relay")
    ap.add_argument("cmd", choices=["eval", "gate", "write-report"])
    args = ap.parse_args(argv)
    rep = evalrun.evaluate()
    if args.cmd == "write-report":
        evalrun.write_stored()
        return 0
    for name, row in rep["detectors"].items():
        print(f"{name:22} recall {row['recall']:.2f}  false/h {row['false_per_hour']:.2f}  median delay {row['median_delay_s']}s  gate {'PASS' if row['passes_gate'] else 'FAIL'}")
        for k, c in row["by_class"].items():
            print(f"    {k:12} {c['detected']}/{c['cases']}")
    if args.cmd == "gate":
        final = rep["detectors"]["persistent-si+trend"]
        print(json.dumps({"gate": rep["gate"], "pass": final["passes_gate"]}))
        return 0 if final["passes_gate"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
