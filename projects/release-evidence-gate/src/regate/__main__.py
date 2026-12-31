"""python -m regate test|prod report.sarif...  Exit 1 holds the release. No exceptions are read here."""

import sys
from pathlib import Path

from regate import core


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in core.ENVS:
        print("usage: python -m regate test|prod report.sarif...", file=sys.stderr)
        return 2
    held = 0
    for path in argv[1:]:
        try:
            _, found = core.read_sarif(Path(path).read_text())
        except (OSError, core.BadInput) as e:
            print(f"{path}: {e}", file=sys.stderr)
            return 2
        for f in found:
            if f["severity"] == "critical" or (f["severity"] == "high" and argv[0] == "prod"):
                held += 1
                print(f"HOLD {f['severity']} {f['title']} ({f['where']})")
    print(f"{'HOLD' if held else 'SHIP'}: {held} blocking finding(s) in {len(argv) - 1} report(s)")
    return 1 if held else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
