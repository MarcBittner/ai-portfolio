from __future__ import annotations

import argparse
import sys

from . import evalrun


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="sdesk")
    ap.add_argument("cmd", choices=["eval", "gate", "write-report"])
    args = ap.parse_args(argv)
    if args.cmd == "write-report":
        evalrun.write_stored()
        return 0
    rep = evalrun.evaluate()
    print(f"clean feeds: {rep['clean_false_findings']} false findings")
    for d, p in rep["by_defect"].items():
        print(f"{d:15} found {p['detected']}/{p['seeds']}  other classes {p['other_classes_flagged']}  "
              f"inherited crashed {p['fragile_crashed']}/{p['seeds']}  corr inherited {p['fragile_corr']}  hardened {p['hardened_corr']}")
    print(f"all defects at once, hardened rank correlation {rep['all_defects_hardened_corr']}")
    print("gate", "PASS" if rep["passes_gate"] else "FAIL")
    return 0 if rep["passes_gate"] or args.cmd == "eval" else 1


if __name__ == "__main__":
    sys.exit(main())
