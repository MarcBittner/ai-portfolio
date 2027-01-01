"""python tools/make_cases.py: writes the six demo folders into the package."""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from tools.papers import CASES, build_case  # noqa: E402

OUT = ROOT / "src/claimtrace/data/cases"


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    index = []
    for seed, case in enumerate(CASES):
        folder = OUT / case["id"]
        folder.mkdir(parents=True)
        papers = []
        for name, title, data in build_case(case, seed + 7):
            (folder / name).write_bytes(data)
            papers.append({"file": name, "title": title})
        names = {k: case[k] for k in ("tenant", "landlord", "issuer", "unit", "merchant") if k in case}
        index.append({"id": case["id"], "kind": case["kind"], "title": case["title"], "names": names,
                      "papers": papers})
    (OUT / "index.json").write_text(json.dumps(index, indent=1) + "\n")


if __name__ == "__main__":
    main()
