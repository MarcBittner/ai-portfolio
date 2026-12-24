"""sharedfate scan app/ --baseline sharedfate.json --fail-on new"""

import argparse
import json
import sys
from pathlib import Path

from .check import baseline, check, new_findings
from .scan.report import RULES, scan

SKIP = {".venv", "venv", "node_modules", ".git", "site-packages", "__pycache__"}


def read_folder(folder: Path) -> dict[str, str]:
    if folder.is_file():
        return {folder.name: folder.read_text(errors="replace")}
    folder = folder.resolve()
    paths = (p for p in sorted(folder.rglob("*.py")) if not SKIP & set(p.relative_to(folder).parts))
    # With the name of the folder, so that `from app.deps import ...` is found when `app/` is scanned.
    return {str(p.relative_to(folder.parent)): p.read_text(errors="replace") for p in paths if p.is_file()}


def _print(finding, mark: str) -> None:
    print(f"{mark}{finding.file}:{finding.line}: {finding.rule}: {finding.callee} {RULES[finding.rule]}")
    if len(finding.chain) > 1:
        print("    " + " > ".join(f"{s.function} ({s.file}:{s.line})" for s in finding.chain))
    print(f"    reached from {', '.join(finding.routes[:4])}" + (" ..." if len(finding.routes) > 4 else ""))


def _scan(args) -> int:
    result = scan(read_folder(args.folder))
    if not result.routes:
        print(f"no FastAPI routes found in {args.folder}", file=sys.stderr)
        return 2
    if args.write_baseline:
        path = args.baseline or Path("sharedfate.json")
        path.write_text(json.dumps(baseline(result), indent=1) + "\n")
        print(f"{len(result.findings)} findings written to {path}")
        return 0
    old: dict[str, int] = {}
    if args.baseline:
        try:
            old = json.loads(args.baseline.read_text())
        except (OSError, ValueError) as error:
            print(f"cannot read the baseline {args.baseline}: {error}\n"
                  "Make one with: sharedfate scan FOLDER --baseline FILE --write-baseline", file=sys.stderr)
            return 2
    fresh = new_findings(result, old)
    if args.json:
        print(json.dumps({**result.as_dict(), "new": [f.keys[0] for f in fresh]}, indent=1))
    else:
        for finding in result.findings:
            _print(finding, "NEW " if finding in fresh else "old " if args.baseline else "")
        for gap in result.unfollowed:
            print(f"could not follow {gap.file}:{gap.line}: {gap.call}: {gap.why}")
        for broken in result.unreadable:
            print(f"could not read {broken['file']}:{broken['line']}: {broken['why']}")
        print(f"{len(result.routes)} routes, {result.share_followed:.0%} of project calls followed, "
              f"{len(result.findings)} findings, {len(fresh)} new")
    failed = {"never": False, "any": bool(result.findings), "new": bool(fresh)}[args.fail_on]
    return 1 if failed else 0


def _plan(args) -> int:
    traffic = args.traffic.read_text() if args.traffic else ""
    answer = check(read_folder(args.folder), traffic, args.processes, args.pool, args.db_limit)
    if args.terraform:
        args.terraform.write_text(answer["terraform"])
    print(answer["plan"]["reason"])
    for number, plan in enumerate(answer["plan"]["plans"], 1):
        parts = " | ".join(f"{', '.join(s['areas'])} x{s['processes']}" for s in plan["slices"])
        print(f"{number}. {parts}   {plan['score']:,.0f} requests lost")
    return 0 if answer["plan"]["plans"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sharedfate", description="Which parts of a FastAPI service fail together?")
    commands = parser.add_subparsers(required=True)
    one = commands.add_parser("scan", help="list the lines that let one slow call stop other areas")
    one.add_argument("folder", type=Path)
    one.add_argument("--baseline", type=Path, help="findings that are already known")
    one.add_argument("--write-baseline", action="store_true")
    one.add_argument("--fail-on", choices=["new", "any", "never"], default="new")
    one.add_argument("--json", action="store_true")
    one.set_defaults(run=_scan)
    two = commands.add_parser("plan", help="group the areas into slices")
    two.add_argument("folder", type=Path)
    two.add_argument("--traffic", type=Path, help="CSV: method,path,requests per minute")
    two.add_argument("--processes", type=int, default=4)
    two.add_argument("--pool", type=int, default=5, help="database connections per process")
    two.add_argument("--db-limit", type=int, default=100, help="max_connections of the database")
    two.add_argument("--terraform", type=Path, help="write the rules and services to this file")
    two.set_defaults(run=_plan)
    args = parser.parse_args(argv)
    if not args.folder.exists():
        print(f"{args.folder} does not exist", file=sys.stderr)
        return 2
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
