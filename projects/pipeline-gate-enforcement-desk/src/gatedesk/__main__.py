"""python -m gatedesk <pipeline file> [--require tests,approval] [--protected production]

For use inside a pipeline. Ends with 0 when each required gate holds, 1 when one does not, 2 when the file cannot be read.
"""

import argparse
import sys
from pathlib import Path

from .errors import ReadError
from .model import GATES
from .verdict import judge, read


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gatedesk", description="Fails when a required gate would let a bad release through.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--require", default=",".join(GATES), help=f"gates to require, from {', '.join(GATES)}")
    parser.add_argument("--protected", default="", help="environments that have a required approver")
    options = parser.parse_args(arguments)
    wanted = [g for g in options.require.split(",") if g]
    if strange := [g for g in wanted if g not in GATES]:
        parser.error(f"unknown gate {', '.join(strange)}")
    try:
        cells = judge(read(options.file.read_text(), protected=[p for p in options.protected.split(",") if p]))
    except (ReadError, OSError, UnicodeDecodeError) as error:
        line = getattr(error, "line", None)
        print(f"{options.file}{f':{line}' if line else ''}: {error}", file=sys.stderr)
        return 2
    failed = False
    for gate in wanted:
        cell, why = cells[gate], ""
        failed |= cell.status != "holds"
        worst = cell.worst
        if worst and worst.loss:
            why = f"  line {worst.loss.line}: {worst.loss.text}"
        elif worst and cell.status in ("skipped", "unknown") and worst.hops:
            why = f"  {worst.route.label}: {worst.hops[-1].text or worst.hops[0].text}"
        elif cell.status == "unknown" and cell.notes:
            why = f"  line {cell.notes[0][0]}: {cell.notes[0][1]}"
        print(f"{cell.status:8} {GATES[gate]}{why}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
