"""Pipeline gate: python -m releaseguard.cli plan.json [live.json]. Exit 1 on a failed check or drift."""

import sys
from pathlib import Path

from . import drift, plan, policy


def main(argv: list[str]) -> int:
    code = plan.resources(Path(argv[0]))
    results = policy.evaluate(code)
    for r in results:
        print(("PASS" if r["ok"] else "FAIL"), r["rule"], ", ".join(r["failed"]))
    changes = drift.compare(code, plan.resources(Path(argv[1]))) if len(argv) > 1 else []
    for c in changes:
        print(f"DRIFT {c['address']} {c['attribute']}: code={c['code']!r} live={c['live']!r}")
    return 0 if policy.passes(results) and not changes else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
