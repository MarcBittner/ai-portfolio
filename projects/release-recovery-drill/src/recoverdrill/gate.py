"""Pipeline gate: exit 1 when a migration cannot be undone by rolling the application back."""

import sys
from pathlib import Path

from .releases import classify


def main(paths: list[str]) -> int:
    if not paths:
        print("usage: python -m recoverdrill.gate <migration.sql> ...")
        return 2
    failed = False
    for path in paths:
        for change in classify(Path(path).read_text()):
            safe = change["kind"] == "compatible"
            failed = failed or not safe
            print(f"{'ok  ' if safe else 'STOP'} {path}: {change['kind']}: {change['sql']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
