"""CI entry: exit 1 when the candidate regresses against main."""

import argparse
import sys

from . import bench


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="perfgate")
    p.add_argument("--candidate", required=True)
    p.add_argument("--reps", type=int, default=5)
    a = p.parse_args(argv)
    r = bench.ab("main", a.candidate, reps=a.reps)
    print(
        f"{r['verdict'].upper()} p95 {r['base_p95_ms']} -> {r['cand_p95_ms']} ms "
        f"({r['change_pct']:+}%, z {r['z']})"
    )
    return 1 if r["verdict"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
