"""python -m cutover [scenario.json] [--out DIR]: exit 0 go, 1 no go, 2 bad input."""

import json
import sys
from pathlib import Path

from .handover import files
from .report import report
from .sample import SCENARIO
from .schema import Scenario


def main(argv: list[str]) -> int:
    out = None
    if "--out" in argv:
        i = argv.index("--out")
        out, argv = Path(argv[i + 1]), argv[:i] + argv[i + 2:]
    try:
        scenario = Scenario.model_validate(json.loads(Path(argv[0]).read_text()) if argv else SCENARIO)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    result = report(scenario)
    for check in result["checks"]:
        print("PASS" if check["ok"] else "FAIL", check["title"], "-", check["detail"])
    if out:
        out.mkdir(parents=True, exist_ok=True)
        for name, text in files(scenario).items():
            (out / name).write_text(text)
    print("GO" if result["go"] else "NO GO")
    return 0 if result["go"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
