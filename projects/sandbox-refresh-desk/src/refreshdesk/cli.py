"""Command line form of the same checks, for a CI job."""
import argparse
import sys

from . import model, ops


def main(argv=None):
    parser = argparse.ArgumentParser(prog="refreshdesk")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="what a sandbox refresh would overwrite")
    p.add_argument("--sandbox", choices=list(model.SANDBOXES), required=True)
    g = sub.add_parser("gate", help="release checks; exit 1 when blocked")
    g.add_argument("--target", choices=["staging", "production"], required=True)
    g.add_argument("--approver", default="")
    args = parser.parse_args(argv)
    state = ops.new_state()
    if args.cmd == "plan":
        lost = ops.drift(state, args.sandbox)
        for key in lost:
            print(f"would overwrite: {model.COMPONENTS[key][0]}")
        print(f"{len(lost)} hand edit(s) not in git")
        return 0
    checks = ops.gate(state, args.target, args.approver)
    for c in checks:
        print(f"{'pass' if c['ok'] else 'FAIL'}  {c['name']}: {c['detail']}")
    return 0 if all(c["ok"] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
