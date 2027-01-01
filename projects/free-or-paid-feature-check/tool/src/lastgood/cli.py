"""The command you run on your own computer."""

import argparse
import json
import sys
from importlib.metadata import entry_points

from lastgood import __version__
from lastgood.compare import compare
from lastgood.profile import part, profile
from lastgood.read import Unreadable, plural

EPILOG = """\
examples:
  lastgood accept orders.csv            remember this file as the last good one
  lastgood check orders_today.csv       say what changed since then
  lastgood compare OLD.csv NEW.csv      compare two files without remembering anything

exit status: 0 nothing changed, 1 something changed, 2 the file could not be read
"""


def save(path, data):
    for col in data["columns"]:
        col.pop("mark_digest", None)
        # The saved profile keeps counts and fingerprints, never a value from the file.
        for info in col.get("kinds", {}).values():
            info.pop("value", None)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if data["format"] != 1:
            raise ValueError
        return data
    except FileNotFoundError:
        raise Unreadable(f'no saved profile at {path}. Run "lastgood accept FILE" on a good file first') from None
    except (OSError, ValueError, KeyError, TypeError):
        raise Unreadable(f"{path} is not a profile this version can read") from None


def team_rules(args):
    teamrules = part("teamrules")
    return teamrules.load(args.rules) if teamrules else {}


def report(args, found, new):
    if args.json:
        print(json.dumps({"file": new["file"], "rows": new["rows"], "changes": found}, indent=1))
    elif found:
        print(f"{plural(len(found), 'change')} in {new['file']}:")
        for f in found:
            print(f"- {f['text']}")
    else:
        print(f"No change: {new['file']} matches the last good file.")
    return 1 if found else 0


def run_accept(args):
    data = profile(args.file, delimiter=args.delimiter)
    save(args.profile, data)
    print(f"Saved {data['file']} as the last good file: {plural(data['rows'], 'row')}, "
          f"{plural(len(data['columns']), 'column')}. Profile: {args.profile}")
    return 0


def run_check(args):
    old = load(args.profile)
    rules = team_rules(args)
    new = profile(args.file, mark=old["rows"], delimiter=args.delimiter, rules=rules)
    found = compare(old, new, rules)
    history = part("history")
    if history:
        history.add(args.profile, new["file"], found)
    return report(args, found, new)


def run_compare(args):
    rules = team_rules(args)
    old = profile(args.old, delimiter=args.delimiter)
    new = profile(args.new, mark=old["rows"], delimiter=args.delimiter, rules=rules)
    return report(args, compare(old, new, rules), new)


def run_history(args):
    entries = part("history").read(args.profile)
    if not entries:
        print("No checks yet.")
    for e in entries:
        print(f"{e['when']}  {e['file']}  {plural(len(e['changes']), 'change')}")
    return 0


def parser():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--profile", default="lastgood.json", help="where the last good file is remembered")
    shared.add_argument("--delimiter", default=",", help="the character between cells (default: comma)")
    shared.add_argument("--rules", default="lastgood-rules.json", help="the team's rule file, if there is one")
    shared.add_argument("--json", action="store_true", help="print the result as JSON")
    p = argparse.ArgumentParser(
        prog="lastgood",
        description="Compare a new CSV file with the last good one and say in plain words what changed: "
        "columns, kinds of values, number of rows, empty cells, doubled rows.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--version", action="version", version=f"lastgood {__version__}")
    commands = p.add_subparsers(title="commands", metavar="COMMAND")

    def command(name, help, run, *files):
        c = commands.add_parser(name, help=help, description=help, parents=[shared])
        for f in files:
            c.add_argument(f.lower(), metavar=f)
        c.set_defaults(run=run)
        return c

    command("accept", "remember FILE as the last good file", run_accept, "FILE")
    command("check", "compare FILE with the last good file", run_check, "FILE")
    command("compare", "compare OLD NEW without remembering anything", run_compare, "OLD", "NEW")
    if part("history"):
        command("history", "list earlier checks", run_history)
    for extension in entry_points(group="lastgood.extensions"):
        extension.load()(command)
    return p


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    if not hasattr(args, "run"):
        p.print_help()
        return 2
    try:
        if len(args.delimiter) != 1:
            raise Unreadable("the delimiter must be one character")
        return args.run(args)
    except Unreadable as e:
        print(f"lastgood: {e}", file=sys.stderr)
        return 2
