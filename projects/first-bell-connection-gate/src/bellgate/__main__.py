"""The same check for a pipeline: python -m bellgate DIR [--base DIR] [--traffic 120]

Exit code 0: ship, or ship with a condition. 1: hold. 2: files missing or not readable."""
import argparse
import sys
from pathlib import Path

from .gate import check, comment
from .sample import read_dir


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bellgate", description=__doc__)
    p.add_argument("dir", type=Path, help="folder with manifests, Terraform, profile.yaml and a traffic .csv")
    p.add_argument("--base", type=Path, help="the same folder before the change")
    p.add_argument("--traffic", type=int, default=100, help="percent of the exported traffic (10 to 300)")
    a = p.parse_args(argv)
    for folder in filter(None, (a.dir, a.base)):
        if not folder.is_dir():
            print(f"{folder} is not a folder", file=sys.stderr)
            return 2
    if not 10 <= a.traffic <= 300:
        print("--traffic must be 10 to 300", file=sys.stderr)
        return 2
    report = check(read_dir(a.dir), read_dir(a.base) if a.base else None, a.traffic)
    print(comment(report))
    return {"ship": 0, "condition": 0, "hold": 1, "unknown": 2}[report["verdict"]["level"]]


if __name__ == "__main__":
    sys.exit(main())
