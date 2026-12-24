"""python -m perimeter policy.json --log trail.json --org org.json --target ou-1234. Exit 0: go, 1: hold, 2: bad input."""

import argparse
import sys
from pathlib import Path

from .policy import load_json
from .release import policy_from, record
from .replay import Scenario, run
from .trail import records_from


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="perimeter")
    ap.add_argument("policy", type=Path, help="policy JSON, or the output of terraform show -json")
    ap.add_argument("--log", type=Path, required=True, help="CloudTrail records")
    ap.add_argument("--org", type=Path, required=True, help="organization map")
    ap.add_argument("--target", help="where the policy will be attached; read from the plan when it says so")
    ap.add_argument("--days", type=int, default=45)
    a = ap.parse_args(argv)
    try:
        got = policy_from(a.policy.read_text())
        s = Scenario.load(
            got["policy"] or "",
            a.org.read_text(),
            records_from(load_json(a.log.read_text(), "The log")),
            a.target or got["target"] or "",
            a.days,
            policy_name=got["name"] or a.policy.stem,
        )
        result = run(s)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(record(s, result))
    return 0 if result.go else 1


if __name__ == "__main__":
    sys.exit(main())
