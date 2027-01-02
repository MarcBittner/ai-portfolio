"""`python -m lakecheck` serves the page; `python -m lakecheck check plan.json` is for a pipeline."""

import argparse
import json
import sys
from pathlib import Path

from lakecheck.review import review

DATA = Path(__file__).parent / "data"


def load(path):
    return json.loads(Path(path).read_text())


def check(args):
    try:
        answer = review(load(args.plan), load(args.grants), load(args.owners))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"Cannot check this plan: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    print(answer["sentence"])
    for f in answer["findings"]:
        print(f"  {f['reader']}  {f['table']}.{f['column']}  [{f['code']}] {f['reason']} ({f['source']})")
    return 0 if answer["state"] == "ready" else 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="lakecheck")
    commands = parser.add_subparsers(dest="command")
    one = commands.add_parser("check", help="end with 1 when the change must not be merged")
    one.add_argument("plan", help="output of terraform show -json")
    one.add_argument("--grants", default=DATA / "grants.json", help="output of aws lakeformation list-permissions")
    one.add_argument("--owners", default=DATA / "owners.json", help="the data owners' list")
    commands.add_parser("serve", help="serve the page (the default)")
    args = parser.parse_args(argv)
    if args.command == "check":
        return check(args)
    from lakecheck.server import serve

    serve()
    return 0


if __name__ == "__main__":
    sys.exit(main())
