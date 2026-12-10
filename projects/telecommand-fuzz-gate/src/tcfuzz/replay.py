"""python -m tcfuzz.replay <release> <frame-hex>...  exits 1 if the frames still crash that release."""

from __future__ import annotations

import sys

from tcfuzz import target as t


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in t.RELEASES:
        print(__doc__, "releases:", ", ".join(t.RELEASES))
        return 2
    out = t.replay(argv[0], [bytes.fromhex(h) for h in argv[1:]])
    print(f"CRASH {out['fault']} at frame {out['frame']}: {out['detail']}" if out["fault"] else "no crash")
    return 1 if out["fault"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
