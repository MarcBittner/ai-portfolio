"""Pipeline gate: exit 1 when a proposed fix breaks a guardrail."""
import sys

from .changes import review


def main(argv):
    result = review(argv[0], argv[1])
    for c in result["checks"]:
        print(f"{'PASS' if c['ok'] else 'FAIL'}  {c['control']:4}  {c['name']}")
    return 0 if result["approved"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
