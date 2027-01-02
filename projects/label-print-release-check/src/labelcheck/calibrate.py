"""Sets the limits from the practice rolls, by rules written down here. Run once, before the page's rolls.

python -m labelcheck.calibrate WORKDIR
"""

import json
import math
import sys
from pathlib import Path

from . import decide
from .build import DATA, PRACTICE_ROLLS, RECORD

# A character is taken to read as another one when it is closer to that one by this share of
# what sets the two apart. The same at every setting.
CONTENT_GAIN = 0.30
GLARE = 0.05


def load(work: Path) -> list[tuple[dict, dict]]:
    rows = []
    for roll in range(1, PRACTICE_ROLLS + 1):
        answers = json.loads((work / "answers" / f"P{roll}.json").read_text())
        rows += [(m, answers[m["id"]]) for m in json.loads((work / f"measured-{roll}.json").read_text())]
    return rows


def limits_from(rows: list[tuple[dict, dict]], record: dict) -> dict:
    fit = math.floor(min(m["fit"] for m, a in rows if not a["bad"]) * 0.9 * 100) / 100
    base = {"fit": fit, "glare": GLARE, "content_gain": CONTENT_GAIN, "print": dict.fromkeys(decide.SETTINGS, 1e9)}
    # Only labels that get as far as the print measure can tell where its limit belongs.
    reach = [(m, a) for m, a in rows if decide.decide(m, record, base, "middle")["decision"] == "pass"]
    good = [m["print"]["score"] for m, a in reach if not a["bad"]]
    faulty = [m["print"]["score"] for m, a in reach if a["bad"] and m["print"]["score"] > 0]
    most = sorted(good)[math.ceil(0.95 * len(good)) - 1]
    return {
        "version": "limits-1",
        "fit": fit,
        "glare": GLARE,
        "content_gain": CONTENT_GAIN,
        "print": {
            # loose: twice what the worst good practice label showed.
            "loose": math.ceil(2 * max(good) * 100) / 100,
            # middle: 19 in 20 good practice labels pass.
            "middle": math.ceil(most * 1000) / 1000,
            # strict: every practice fault that left any trace is held.
            "strict": math.floor(min(faulty) * 0.9 * 1000) / 1000,
        },
    }


def main(work: Path) -> None:
    record = json.loads(RECORD.read_text())
    rows = load(work)
    limits = limits_from(rows, record)
    (DATA / "limits.json").write_text(json.dumps(limits, indent=2) + "\n")
    summary = {}
    for setting in decide.SETTINGS:
        held = {m["id"]: decide.decide(m, record, limits, setting)["decision"] == "person" for m, _ in rows}
        summary[setting] = {
            "bad_passed": sum(not held[m["id"]] for m, a in rows if a["bad"]),
            "bad": sum(a["bad"] for _, a in rows),
            "good_stopped": sum(held[m["id"]] for m, a in rows if not a["bad"]),
            "good": sum(not a["bad"] for _, a in rows),
        }
    practice = {"labels": len(rows), "limits": limits, "result": summary}
    (DATA / "practice.json").write_text(json.dumps(practice, indent=2) + "\n")
    print(json.dumps(practice, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
