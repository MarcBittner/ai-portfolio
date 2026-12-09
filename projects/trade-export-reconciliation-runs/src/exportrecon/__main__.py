"""CLI for a scheduler: exit 0 clean, 1 breaks found, 2 blocked or unreadable."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import pipeline


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="exportrecon")
    p.add_argument("blotter", type=Path)
    p.add_argument("broker", type=Path)
    p.add_argument("--model", action="store_true", help="ask the model for the column mapping")
    args = p.parse_args(argv)
    try:
        report = pipeline.run(args.blotter.read_text(), args.broker.read_text(), args.model)
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    json.dump(report, sys.stdout, indent=2)
    print()
    return {"clean": 0, "breaks": 1, "blocked": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
