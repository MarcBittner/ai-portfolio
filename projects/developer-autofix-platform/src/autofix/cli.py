"""The same queue, drafts and gates from a terminal."""

import argparse

from .engine import Desk


def main(argv=None):
    parser = argparse.ArgumentParser(prog="autofix")
    parser.add_argument("command", choices=["queue", "fix"])
    parser.add_argument("finding", nargs="?")
    args = parser.parse_args(argv)
    desk = Desk()
    if args.command == "queue":
        for fid in desk.findings:
            f = desk.view(fid)
            print(f"{fid}  {f['priority']}  {f['score']:>3}  {f['repo']:<22} {f['title']}")
        return 0
    if args.finding not in desk.findings:
        parser.error("fix needs a finding id from 'autofix queue'")
    f = desk.view(args.finding)
    while f["more_drafts"] and f["status"] != "ready for pull request":
        f = desk.draft(args.finding)
        d = f["drafts"][-1]
        print(f"\n{d['summary']}")
        for g in d["gates"]:
            print(f"  {'pass' if g['passed'] else 'FAIL'}  {g['gate']}: {g['detail']}")
    ok = f["status"] == "ready for pull request"
    if ok:
        print("\n" + f["drafts"][-1]["diff"])
    return 0 if ok else 1
