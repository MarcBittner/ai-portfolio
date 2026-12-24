"""The same rules as a pipeline step: python -m harvestdesk.gate live.json new.json --declared 96

Exit code 0: safe to publish as is. 3: a person has to look. 2: the input cannot be read.
"""

import argparse
import sys
from pathlib import Path

from .service import Refused, check

HOLD = ("ask", "reject", "duplicate", "older", "wait", "unread")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="harvestdesk.gate")
    p.add_argument("live", type=Path)
    p.add_argument("harvest", type=Path)
    p.add_argument("--declared", type=int, help="how many records the source says it holds")
    p.add_argument("--nights", type=int, default=2)
    p.add_argument("--limit", type=float, default=10, help="largest share to remove in one night, in percent")
    p.add_argument("--missed", type=int, default=0, help="complete nights the absent records were already missing")
    a = p.parse_args(argv)
    try:
        got = check(a.live.read_text(), a.harvest.read_text(), a.declared, a.nights, a.limit, a.missed)
    except (Refused, OSError, UnicodeDecodeError) as error:
        print(error, file=sys.stderr)
        return 2
    print(got["verdict"]["head"], got["verdict"]["text"])
    for i in got["items"]:
        if i["action"] != "same":
            print(f"{i['action']:<10} {i['new_key'] or i['key']}: {i['why']}")
    return 3 if any(got["counts"].get(h) for h in HOLD) else 0


if __name__ == "__main__":
    sys.exit(main())
