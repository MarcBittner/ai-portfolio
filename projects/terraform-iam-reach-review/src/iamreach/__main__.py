"""CI use: `python -m iamreach plan.json [--live live.json]`. Exit 0 pass, 1 anything else."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from iamreach.evaluate import run_eval
from iamreach.review import review


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="iamreach")
    ap.add_argument("plan", help="output of `terraform show -json`, or the word eval")
    ap.add_argument("--live", help="JSON read of the live account")
    args = ap.parse_args(argv)
    if args.plan == "eval":
        result = run_eval()
        print(json.dumps({k: result[k] for k in ("reviewer", "diff_only", "gate")}, indent=2))
        return 0 if result["gate"]["passed"] else 1
    live = json.loads(Path(args.live).read_text()) if args.live else None
    rev = review(json.loads(Path(args.plan).read_text()), live, "cli")
    print(f"{rev.verdict['label']}: {rev.verdict['why']}")
    for f in rev.findings:
        print(f"  [{f['severity']}] {f['title']}")
        for c in f["chain"]:
            print(f"      {c['step']}")
    for g in rev.gaps:
        print(f"  [unverified] {g['source']} on {g['role']}: {g['why']}")
    return 0 if rev.verdict["decision"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
