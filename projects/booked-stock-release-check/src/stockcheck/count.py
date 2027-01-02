"""Four ways of checking the same releases, and how often each is wrong.

`python -m stockcheck.count second` runs the second set of 60 and writes second_run.json.
"""

import json
import sys
import tempfile
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from . import generator
from .check import analyse, own_test
from .messages import problems

FIRST_SEED = 41
SECOND_SEED = 907
REAL_FIELDS = ("ConsumptionBOMQuantity", "ReportedGoodQuantity", "ReportedErrorQuantity")
WAYS = (
    ("own test", "Each change's own test"),
    ("refused", "Was any message refused?"),
    ("stock", "Stock compared, without what each change says it moves"),
    ("statements", "Stock compared, with what each change says it moves (this page)"),
)
SECOND_FILE = Path(__file__).with_name("second_run.json")


def _message(message):
    for value in message["content"].values():
        if isinstance(value, list):
            for line in value:
                for field in REAL_FIELDS:
                    if field in line:
                        line[field] = Decimal(line[field])
    return message


def _load(path):
    data = json.loads(Path(path).read_text())
    for release in data["releases"]:
        release["messages"] = [_message(m) for m in release["messages"]]
        for change in release["changes"]:
            test = change["test"]
            expect = {(item, place): Decimal(qty) for item, place, qty in test["expect"]}
            change["test"] = (_message(test["message"]), expect)
    return data


def field_problems(path):
    data = _load(path)
    return [p for r in data["releases"] for m in r["messages"] for p in problems(m)]


def verdicts(path):
    """What each way says about each release: 'stop', 'go', or 'hand' with the changes to test by hand."""
    data = _load(path)
    items = data["items"]
    out = []
    for release in data["releases"]:
        changes = release["changes"]
        result = analyse(changes, items, release["messages"])
        tests_pass = all(own_test(c, changes, items) for c in changes)
        untouched = [no for no, status in result["status"].items() if status == "needs-hand"]
        held = "held" in result["status"].values()
        out.append({
            "id": release["id"],
            "own test": "go" if tests_pass else "stop",
            "refused": "stop" if result["refused"] else "go",
            "stock": "stop" if result["differs"] else "go",
            "statements": "stop" if held else "hand" if untouched else "go",
            "by_hand": untouched,
        })
    return out


def score(said, truth):
    by_id = {t["id"]: t for t in truth}
    faulty = [v for v in said if by_id[v["id"]]["faulty"]]
    good = [v for v in said if not by_id[v["id"]]["faulty"]]

    def unseen(v):
        return by_id[v["id"]]["kind"].startswith("unseen")

    def asked(v):
        return v["statements"] == "hand" and set(by_id[v["id"]]["changes"]) <= set(v["by_hand"])

    ways = []
    for key, name in WAYS:
        through = [v for v in faulty if v[key] != "stop"]
        if key == "statements":
            # A fault this way only asks a person to test is neither found nor passed: it has its own line.
            through = [v for v in through if not (unseen(v) and asked(v))]
        ways.append({
            "key": key,
            "name": name,
            "faulty_let_through": len(through),
            "good_stopped": sum(v[key] == "stop" for v in good),
        })
    return {
        "releases": len(said),
        "faulty": len(faulty),
        "good": len(good),
        "ways": ways,
        "unseen": {
            "faulty": sum(unseen(v) for v in faulty),
            "asked_for_hand_test": sum(unseen(v) and asked(v) for v in faulty),
        },
        "good_asked_for_hand_test": sum(v["statements"] == "hand" for v in good),
        "good_with_wanted_differences": sum(v["stock"] == "stop" for v in good),
        "missed": [
            {"release": v["id"], "fault": by_id[v["id"]]["kind"]}
            for v in faulty
            if v["statements"] != "stop" and not (unseen(v) and asked(v))
        ],
    }


def run(seed, roles):
    with tempfile.TemporaryDirectory() as folder:
        generator.write(folder, seed, roles)
        said = verdicts(Path(folder) / "releases.json")
        truth = json.loads((Path(folder) / "truth.json").read_text())
    return score(said, truth)


@lru_cache(maxsize=1)
def for_page():
    first = run(FIRST_SEED, generator.FIRST_ITEMS)
    second = json.loads(SECOND_FILE.read_text()) if SECOND_FILE.exists() else None
    return {"first": first, "second": second}


if __name__ == "__main__" and sys.argv[1:] == ["second"]:
    if SECOND_FILE.exists():
        sys.exit("second_run.json exists: the second set is run once")
    SECOND_FILE.write_text(json.dumps(run(SECOND_SEED, generator.SECOND_ITEMS), indent=1) + "\n")
    print(SECOND_FILE.read_text())
