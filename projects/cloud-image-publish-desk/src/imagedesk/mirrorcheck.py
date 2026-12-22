"""Check a real package mirror: python -m imagedesk.mirrorcheck http://deb.debian.org/debian sid"""

import argparse
import sys
import urllib.request
from datetime import UTC, datetime

from .repo import check_mirror, parse_release


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("suite")
    parser.add_argument("--index", default="main/binary-amd64/Packages.xz")
    parser.add_argument("--max-lag-minutes", type=float, default=720)
    args = parser.parse_args(argv)
    dists = f"{args.base.rstrip('/')}/dists/{args.suite}"
    release = fetch(f"{dists}/Release").decode()
    want = parse_release(release)[1].get(args.index)
    if want is None:
        print(f"{args.index} is not listed in the Release file")
        return 2
    directory = args.index.rsplit("/", 1)[0]
    try:
        index = fetch(f"{dists}/{directory}/by-hash/SHA256/{want[0]}")
    except OSError:
        index = fetch(f"{dists}/{args.index}")
    result = check_mirror(release, index, args.index, datetime.now(UTC), args.max_lag_minutes)
    print(result)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
