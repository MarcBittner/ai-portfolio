"""CI gate: exit 1 when the candidate makes any step worse."""

import argparse

from .pipeline import VERSIONS
from .scorecard import BASELINE, gate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="rag-gate")
    p.add_argument("--candidate", choices=sorted(VERSIONS), required=True)
    args = p.parse_args(argv)
    g = gate(args.candidate)
    print(f"{args.candidate} vs {BASELINE}: {g['decision'].upper()}")
    for b, c in zip(g["base"]["steps"], g["cand"]["steps"], strict=True):
        rate = f"pass {b['pass_pct']:5}% -> {c['pass_pct']:5}%"
        print(f"  {c['step']:9} {rate}   p95 {b['p95_ms']:5} -> {c['p95_ms']:5} ms")
    for r in g["reasons"]:
        print(f"  blocked: {r}")
    return 1 if g["decision"] == "block" else 0


if __name__ == "__main__":
    raise SystemExit(main())
