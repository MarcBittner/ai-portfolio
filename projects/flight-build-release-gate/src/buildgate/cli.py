"""Pipeline step: exit 0 when a program's build passes the gate, 1 when it is blocked."""
import sys

from .core import Board


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    board = Board()
    if len(args) != 1 or args[0] not in board.programs:
        print("usage: python -m buildgate.cli <" + "|".join(board.programs) + ">")
        return 2
    view = board.view(args[0])
    for c in view["checks"]:
        print(f"{'PASS' if c['ok'] else 'FAIL'}  {c['name']}: {c['detail']}")
    print(f"verdict: {view['verdict']}")
    return 1 if view["blockers"] else 0


if __name__ == "__main__":
    sys.exit(main())
