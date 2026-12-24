"""python -m switchcheck old.json new.json --defs defs/v2.yaml

Exits 0 when nobody's loan answer or reason changes, 1 when one does, 2 when a file cannot be read.
"""
import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from . import definitions
from .causes import DEFINITION_CAUSES, SUPPLIER_CAUSES
from .compare import compare

ROOT = Path(__file__).resolve().parents[2]
IMPORTER = ROOT / "dist" / "server" / "import-cli.js"
DRAFT = {"direction": False, "join_pending": False, "own_transfers": False}


def arguments(argv):
    p = argparse.ArgumentParser(prog="switchcheck", description="Whose numbers move, why, and whose loan answer changes.")
    p.add_argument("current", help="file of the current supplier: JSON in its own format, a list of people, or CSV")
    p.add_argument("new", nargs="?", help="file of the new supplier; leave out to compare two definitions on one file")
    p.add_argument("--defs", default=str(ROOT / "defs/v2.yaml"), help="definition file for both sides")
    p.add_argument("--against", help="second definition file, when only one data file is given")
    p.add_argument("--draft", action="store_true", help="use the new importer without its three rules")
    p.add_argument("--fetched", help="day the data was fetched, YYYY-MM-DD")
    p.add_argument("--min-income", default="3500")
    p.add_argument("--max-days-below-zero", type=int, default=5)
    p.add_argument("--json", metavar="FILE", help="write every result to this file")
    a = p.parse_args(argv)
    if bool(a.new) == bool(a.against):
        p.error("give either two data files, or one data file and --against")
    return a


def imported(a) -> dict:
    command = [os.environ.get("NODE", "node"), str(IMPORTER), a.current, a.new or a.current]
    if a.draft:
        command += ["--rules", json.dumps(DRAFT)]
    if a.fetched:
        command += ["--fetched", a.fetched]
    run = subprocess.run(command, capture_output=True, text=True, check=False)
    if run.returncode:
        raise CannotRead(run.stderr.strip().splitlines()[-1] if run.stderr else "the importer stopped")
    return json.loads(run.stdout)


class CannotRead(Exception):
    pass


def use(path: str) -> dict:
    """Makes a definition file known under a name of its own, wherever it lies."""
    name = str(Path(path).resolve())
    definitions.remember(name, definitions.read(Path(path)))
    return {"base": name, "edit": None}


def main(argv=None) -> int:
    a = arguments(argv)
    try:
        left, right = use(a.defs), use(a.against or a.defs)
        files = imported(a)
    except (CannotRead, definitions.BadDefinition, OSError) as e:
        print(f"switchcheck: {e}", file=sys.stderr)
        return 2
    rule = {"min_income": a.min_income, "max_days_below_zero": a.max_days_below_zero}
    results, moved, changed = [], Counter(), Counter()
    for p in files["people"]:
        new = p["right"] if a.new else p["left"]
        job = {"person": p["person"], "mode": "suppliers" if a.new else "definitions", "fetched_on": files["fetched_on"],
               "lender_rule": rule, "left": {**p["left"], "definition": left},
               "right": {**new, "definition": right}}
        r = compare(job)["result"]
        results.append(r)
        moved.update(list(r["causes"]))
        changed.update(r["answer_causes"])

    kinds = Counter(r["changed"] for r in results)
    for note in files["notes"]:
        print(f"Note: {note}.")
    print(f"{len(results)} people, data fetched on {files['fetched_on']}")
    print(f"{kinds['answer']} would get a different answer, {kinds['reason']} refused for a different reason, "
          f"{kinds['numbers']} other people have a number that moved")
    for cause, (text, _) in {**SUPPLIER_CAUSES, **DEFINITION_CAUSES}.items():
        if moved[cause] or changed[cause]:
            print(f"  {text}: numbers move for {moved[cause]}, answer or reason changes for {changed[cause]}")
    for r in results:
        if r["changed"] in ("answer", "reason"):
            shown = [r[s]["values"]["average_income"] for s in ("left", "right")]
            before, after = (v.get("value") or f"no number ({v['reason']})" for v in shown)
            print(f"  {r['person']}: average income {before} -> {after}, answer {r['left']['answer']} -> {r['right']['answer']}, "
                  f"because of {', '.join(r['answer_causes'])}")
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=1), encoding="utf-8")
    passed = not (kinds["answer"] or kinds["reason"])
    print("PASS" if passed else "FAIL: do not switch everyone")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
