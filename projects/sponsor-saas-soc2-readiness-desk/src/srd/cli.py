from __future__ import annotations

import argparse
import sys

from . import evalrun


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="srd")
    ap.add_argument("cmd", choices=["eval", "gate", "write-report"])
    args = ap.parse_args(argv)
    if args.cmd == "write-report":
        evalrun.write_stored()
        return 0
    rep = evalrun.evaluate()
    print(f"clean system: {rep['clean_false_findings']} false findings, {rep['clean_questions_not_yes']} questions not answered Yes")
    for d, p in rep["by_defect"].items():
        print(f"{d:20} found {p['detected']}/{p['seeds']}  other classes flagged {p['other_classes_flagged']}")
    v = rep["validator"]
    print(f"question verdicts match the hand-written table: {rep['question_agreement']}")
    print(f"answer validator: accepted {v['accepted_good']}/{v['good']} good, rejected {v['rejected_bad']}/{v['bad']} bad")
    print("gate", "PASS" if rep["passes_gate"] else "FAIL")
    return 0 if rep["passes_gate"] or args.cmd == "eval" else 1


if __name__ == "__main__":
    sys.exit(main())
