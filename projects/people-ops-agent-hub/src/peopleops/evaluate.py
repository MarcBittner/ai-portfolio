"""CLI gate for CI: exits 1 if the upgrade gate disagrees with the expected direction."""

import sys

from . import evalm


def main() -> int:
    up, down = evalm.compare("screen-v1", "screen-v2"), evalm.compare("screen-v2", "screen-v1")
    print(up["verdict"], "|", down["verdict"])
    return 0 if up["gate"] and not down["gate"] else 1


if __name__ == "__main__":
    sys.exit(main())
