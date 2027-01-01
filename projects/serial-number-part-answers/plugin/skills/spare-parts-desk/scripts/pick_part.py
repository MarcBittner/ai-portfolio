"""Pick the number to order: the row whose serial range holds the machine and that nothing has replaced.

usage: pick_part.py SERIAL number,serial_from,serial_to,replaced_by [...]
"""

import sys


def tail(serial: str) -> int:
    return int(serial.rsplit("-", 1)[1])


def main(args: list[str]) -> int:
    if len(args) < 2:
        print(__doc__.strip())
        return 2
    serial, rows = args[0], [row.split(",") for row in args[1:]]
    number = tail(serial)
    fitting = [
        (part, replaced_by)
        for part, start, end, replaced_by in rows
        if tail(start) <= number and (end == "-" or number <= tail(end))
    ]
    current = [part for part, replaced_by in fitting if replaced_by == "-"]
    if len(current) != 1:
        print(f"ORDER: none. {len(current)} current numbers cover {serial}.")
        return 1
    old = [part for part, replaced_by in fitting if replaced_by != "-"]
    print(f"ORDER: {current[0]} covers {serial}.")
    if old:
        print(f"Replaced, do not offer: {', '.join(old)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
