"""CI entry point: exit 1 when the gate blocks."""
import sys

from . import core

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m newsroom_ai_release_gate.cli <release-id>")
    result = core.review(sys.argv[1])
    print(result["log"])
    sys.exit(result["exit_code"])
