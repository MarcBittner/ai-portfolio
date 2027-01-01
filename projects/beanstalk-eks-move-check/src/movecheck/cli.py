"""The same check for a pipeline. Exit 0: ready. 1: something would break. 2: could not check."""

import argparse

from .check import SERVICES, check


def main(argv=None):
    parser = argparse.ArgumentParser(prog="movecheck")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("check")
    one.add_argument("service", choices=sorted(SERVICES))
    one.add_argument("--fix", action="append", default=[])
    one.add_argument("--change", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        report = check(args.service, args.fix, args.change)
    except (ValueError, RuntimeError) as error:
        print(f"Not checked: {error}")
        return 2
    print(report["verdict"])
    if report["error"]:
        error = report["error"]
        print(f"  {error['file']} line {error['line']}: {error['problem']}")
        return 2
    for problem in report["problems"]:
        found = next(r for r in report["requests"] if r["id"] == problem["request"])
        old, new = found["beanstalk"], found["eks"]
        # With the same status, the difference is in the answer itself.
        shown = [f"{a['status']} {a['body']}" if old["status"] == new["status"] and a["body"] else a["status"]
                 for a in (old, new)]
        print(f"  {problem['line']} ({found['sent']}: Beanstalk {shown[0]}, EKS {shown[1]})")
    return 1 if report["breaks"] else 0
