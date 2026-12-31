"""Run one check against one tree of the shop, in its own process: runner.py <tree> <check>."""

import json
import sys


def main(tree, name):
    sys.path[:0] = [tree, __file__.rsplit("/", 1)[0]]
    try:
        from checks import CHECKS

        expected, got, passed = CHECKS[name]()
        result = {"status": "passed" if passed else "failed", "expected": expected, "got": got}
    except Exception as error:  # noqa: BLE001 - a change may break the code in any way
        result = {"status": "error", "expected": "the check runs to the end", "got": f"{type(error).__name__}: {error}"}
    print("\n@@" + json.dumps(result))


if __name__ == "__main__":
    main(*sys.argv[1:])
