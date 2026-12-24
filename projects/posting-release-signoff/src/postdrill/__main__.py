"""The same gate for a pipeline: exit 0 signed off, 1 on hold, 2 the file cannot be drilled."""
import argparse
import hashlib
import sys
from pathlib import Path

from .engine import PLANS, DrillError, drill, run
from .release import ReleaseError, parse
from .report import story


def main(argv: list[str] | None = None) -> int:
    args = argparse.ArgumentParser(prog="postdrill", description="Drill one release file.")
    args.add_argument("file", type=Path)
    args.add_argument("--plan", choices=PLANS, default="rolling")
    a = args.parse_args(argv)
    try:
        raw = a.file.read_bytes()
        result = drill(parse(raw.decode()))
    except (OSError, UnicodeDecodeError, ReleaseError, DrillError) as e:
        print(f"Cannot drill {a.file}: {e}", file=sys.stderr)
        return 2
    ways = result.plans[a.plan]
    print(f"{result.release.title}  sha256 {hashlib.sha256(raw).hexdigest()[:12]}")
    print(f"{PLANS[a.plan]}: {sum(t.total for t in ways.values())} cases run, "
          f"{sum(t.failed for t in ways.values())} fail")
    if result.passes(a.plan):
        return 0
    for r, s in result.best(a.plan).items():
        t = result.requirements[a.plan][r]
        print(f"\nHOLD  {result.titles()[r]} ({t.failed} of {t.total})\n  {story(result, s, result.seen[s.id], run(result.release, s, trace=True).steps)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
