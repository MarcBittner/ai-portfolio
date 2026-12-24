"""Compares two SQL files on the sample data: python -m metricgap report.sql definition.sql"""

import sys
from pathlib import Path

from .desk import Desk
from .sqlmodel import Unsupported, align


def main(args: list[str]) -> int:
    if len(args) != 2:
        print("Usage: python -m metricgap report.sql definition.sql")
        return 2
    desk = Desk()
    try:
        report, definition = (desk.read(Path(a).read_text()) for a in args)
        found = desk._explained(definition, align(report, definition))
    except (Unsupported, OSError, UnicodeDecodeError) as e:
        print(e)
        return 2
    print(f"definition {found['start']:.2f}%, report {found['end']:.2f}%")
    for s in found["steps"]:
        print(f"{s['points']:+.2f}  {' / '.join(s['from_sql'])}  ->  {' / '.join(s['to_sql'])}")
    return 1 if found["steps"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
