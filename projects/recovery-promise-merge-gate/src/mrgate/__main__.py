"""python -m mrgate TARGET_DIR MERGE_REQUEST_DIR: prints the merge request comment, exit 1 when blocked, 2 unreadable."""

import sys
from pathlib import Path

from .errors import ReadError
from .gate import FILE_NAMES, compare


def main(args: list[str]) -> int:
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        base, head = [{k: (Path(d) / n).read_text() for k, n in FILE_NAMES.items()} for d in args]
        result = compare(base, head)
    except (OSError, ReadError) as error:
        print(f"Recovery gate: could not read the files. {error}", file=sys.stderr)
        return 2
    print(result["comment"])
    return 1 if result["verdict"] == "blocked" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
