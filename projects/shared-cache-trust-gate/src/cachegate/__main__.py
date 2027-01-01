"""The same gate for a pipeline: python -m cachegate MAIN_FOLDER CHANGE_FOLDER"""

import argparse
import sys
from pathlib import Path

from .buildfile import BuildError
from .gate import check, load

SAYS = {
    "wrong": "WRONG IN CACHE", "failed": "FAILED", "blocked": "NOT RUN", "stopped": "STOPPED",
    "unstable": "NOT REPEATABLE", "hold": "HOLD", "share": "SHARE",
}


def variables(pairs: list[str]) -> dict[str, str]:
    return dict(p.partition("=")[::2] for p in pairs)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="cachegate", description="Which results of this change may a shared cache keep?")
    p.add_argument("main", type=Path, help="folder with the version that filled the cache")
    p.add_argument("change", type=Path, help="folder with the version to check")
    p.add_argument("--main-env", action="append", default=[], metavar="NAME=VALUE")
    p.add_argument("--env", action="append", default=[], metavar="NAME=VALUE")
    o = p.parse_args(argv)
    try:
        for folder in (o.main, o.change):
            if not folder.is_dir():
                raise BuildError(f"{folder} is not a folder")
        got = check(load(o.main, variables(o.main_env)), load(o.change, variables(o.env)))
    except (BuildError, UnicodeDecodeError) as error:
        print(f"cachegate: {error}", file=sys.stderr)
        return 2
    for t in got["targets"]:
        print(f"{SAYS[t['verdict']]:<15} {t['name']}\n{'':<16}{t['why']}")
        for kind, name in t["add"]:
            print(f"{'':<16}fix: add \"{name}\" to {kind}")
    print("Safe to merge on this evidence." if got["safe_to_merge"] else "Do not merge on this cache's green.")
    return 0 if got["safe_to_merge"] else 1


if __name__ == "__main__":
    sys.exit(main())
