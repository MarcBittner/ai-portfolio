"""CLI: python -m cachewhy Dockerfile --changed src/app.ts [--arg GIT_SHA] [--cold]"""

import argparse
import sys
from pathlib import Path

from cachewhy import core, reply


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="cachewhy", description="Why did this Docker build miss the cache?")
    p.add_argument("dockerfile")
    p.add_argument("--changed", action="append", default=[], help="a file the commit changed (repeatable)")
    p.add_argument("--arg", action="append", default=[], help="a build arg whose value changed (repeatable)")
    p.add_argument("--cold", action="store_true", help="the runner starts with an empty cache")
    a = p.parse_args(argv)
    path = Path(a.dockerfile)
    try:
        ignore = path.parent / ".dockerignore"
        report = core.analyze(path.read_text(), ignore.read_text() if ignore.exists() else "",
                              core.Commit(a.changed, a.arg, a.cold))
    except (OSError, core.BadInput) as exc:
        print(f"cachewhy: {exc}", file=sys.stderr)
        return 2
    for s in report["before"]:
        print(f"{'CACHED' if s['hit'] else 'MISS':6}  line {s['line']:>3}  {s['text'][:70]}")
    print("\n" + reply.template(report))
    if report["diff"]:
        print("\n" + report["diff"], end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
