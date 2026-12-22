"""CI gate: python -m aisec systems/*.yaml  (exit 1 when any system is blocked)."""
import sys

import yaml

from .engine import System, gate


def main(paths: list[str]) -> int:
    failed = 0
    for p in paths:
        with open(p, encoding="utf-8") as f:
            r = gate(System.model_validate(yaml.safe_load(f)))
        failed += not r["passed"]
        print(f"{'PASS' if r['passed'] else 'FAIL'} {p} blocking={','.join(r['blocking']) or '-'}")
    return 1 if failed or not paths else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
