"""python -m viewgate change.sql: exit 0 when the view may be published, 1 when it is held."""

import sys
from pathlib import Path

from viewgate import engine


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        result = engine.check(Path(argv[0]).read_text())
    except (engine.Refused, OSError) as error:
        print(f"HOLD: {error}")
        return 1
    for c in result["checks"]:
        print(f"{'pass' if c['passed'] else 'FAIL'}  {c['title']}: {c['detail']}")
    print("PUBLISH" if result["passed"] else "HOLD")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
