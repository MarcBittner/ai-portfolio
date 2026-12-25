"""The same gate for a CI job: exit code 0 ship, 1 blocked, 3 not enough evidence, 2 unreadable input."""
import argparse
import sys
from pathlib import Path

from .gate import GROUPS, run_gate
from .sample import build
from .suite import SuiteError, dump, parse

CODES = {"ship": 0, "block": 1, "unknown": 3}
WORDS = {"ship": "SHIP", "block": "DO NOT SHIP", "unknown": "NOT ENOUGH EVIDENCE"}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m replygate")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("sample", help="print the sample suite")
    g = sub.add_parser("gate", help="compare two versions in a suite file")
    g.add_argument("suite")
    g.add_argument("--live", required=True)
    g.add_argument("--new", required=True)
    g.add_argument("--min-cases", type=int, default=4)
    g.add_argument("--require", default=",".join(GROUPS), help="groups that need enough cases, separated by commas")
    a = p.parse_args(argv)
    if a.command == "sample":
        sys.stdout.write(dump(build()))
        return 0
    try:
        s = parse(Path(a.suite).read_text(encoding="utf-8"))
        required = tuple(x for x in a.require.split(",") if x)
        for v in (a.live, a.new):
            if v not in s.versions:
                raise SuiteError(f"The suite has no replies of version {v}")
        if unknown := [x for x in required if x not in GROUPS]:
            raise SuiteError(f"There is no group {unknown[0]}. Groups: {', '.join(GROUPS)}")
    except (OSError, UnicodeDecodeError, SuiteError) as e:
        print(e, file=sys.stderr)
        return 2
    r = run_gate(s, a.live, a.new, a.min_cases, required)
    t = r["totals"]
    print(f"{WORDS[r['decision']]} {a.new}: passes {t['new']} of {t['cases']} cases, {a.live} passes {t['live']}")
    for x in r["reasons"]:
        print(f"- {x['text']}")
    for c in r["cases"]:
        if c["status"] in ("critical", "worse"):
            print(f"  {c['id']}: {'; '.join(k['why'] for k in c['new']['checks'] if not k['ok'])}")
    return CODES[r["decision"]]


if __name__ == "__main__":
    sys.exit(main())
