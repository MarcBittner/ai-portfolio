from __future__ import annotations

import sys

from .evals import CLASSES, report


def main() -> int:
    r = report()
    failed = False
    for v in r["versions"]:
        scores = "  ".join(f"{c} {v['classes'][c]['right']}/{v['classes'][c]['n']}" for c in CLASSES)
        print(f"{v['version']:32} {scores}")
        for reason in v["blocked_because"]:
            print(f"    blocked: {reason}")
        failed |= v["version"] == r["production"] and bool(v["blocked_because"])
    print(f"{r['n']} labelled pairs, digest {r['digest']}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
