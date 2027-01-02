"""`python -m closingcheck` serves the page; `python -m closingcheck check FOLDER` checks a folder of papers."""

import argparse
import sys
from datetime import date, datetime

from . import folder, history, reading, request, schedule, server
from .rules import day


def check(args):
    try:
        papers = folder.load(args.folder)
        readings = reading.PatternReader().read(papers)
        out = schedule.work_out(papers, readings, args.ask, history.deals(), args.today)
    except KeyError as missing:
        print(f"Cannot check: the term sheet's {missing} was not found.", file=sys.stderr)
        return 2
    except (OSError, ValueError, OverflowError, schedule.DidNotSettle) as error:
        print(f"Cannot check: {error}", file=sys.stderr)
        return 2
    items = out.result.items
    client = next((r.value for r in readings if r.doc == folder.TERM_SHEET and r.field == "borrower"), "the borrower")
    print(f"{len(items)} things to ask for. Expected closing: {day(out.closing)}.")
    print("The closing day uses the middle times of 24 made-up past deals.\n")
    print(request.text(items, out.closing, out.planned, client=client, lead="(your name)"))
    unknown = [f"{k}.txt: not a paper this check knows." for k in papers.papers if k not in folder.NAMES]
    for line in [u.text for u in out.result.unread] + unknown:
        print(f"For a person: {line}")
    return 1 if items else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="closingcheck")
    commands = parser.add_subparsers(dest="command")
    one = commands.add_parser("check", help="check a folder of text papers")
    one.add_argument("folder")
    one.add_argument("--today", type=date.fromisoformat, default=datetime.now().astimezone().date())
    one.add_argument("--ask", choices=list(schedule.CHOICES), default="B")
    args = parser.parse_args(argv)
    if args.command == "check":
        return check(args)
    server.serve()
    return 0


if __name__ == "__main__":
    sys.exit(main())
