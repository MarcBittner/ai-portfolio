"""CI step: `python -m stackgate cdk.out/Stack.template.json` exits 1 while a blocker or control gap is open."""

import json
import sys
from pathlib import Path

from .rules import review


def main(paths: list[str]) -> int:
    failed = False
    for path in paths:
        result = review(json.loads(Path(path).read_text()))
        for f in result["findings"]:
            print(f"{path}: {f['kind']}: {f['title']} [{', '.join(f['resources'])}]")
        failed |= not result["passes"]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
