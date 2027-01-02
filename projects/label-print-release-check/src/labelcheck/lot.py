"""The saved measurements of this lot, and what the limits make of them. Standard library only."""

import csv
import io
import json
from pathlib import Path

from . import decide, score

DATA = Path(__file__).parent / "data"
NOTE = "Sorted by the camera check; release is a person's decision."
KINDS = {
    "broken": "Character broken or filled in",
    "sign": "Minus sign or decimal point gone",
    "pale": "Pale band across a field",
    "smear": "Smear over required print",
    "mismatch": "Code or text of another lot",
    "old_artwork": "Old artwork version",
    "plain": "Ordinary good label",
    "tilted": "Good, photographed tilted",
    "uneven_light": "Good, uneven light",
    "glare_beside": "Good, glare beside the text",
    "shifted": "Good, print shifted 0.3 mm",
    "heavy_ink": "Good, slightly heavier ink",
    "margin_speck": "Good, speck in the margin",
}


def _read(path: Path):
    return json.loads(path.read_text())


RECORD = _read(DATA / "record.json")
LIMITS = _read(DATA / "limits.json")
MEASURED = [m for path in sorted((DATA / "measurements").glob("roll-*.json")) for m in _read(path)]
ANSWERS = {k: v for path in sorted((DATA / "answers").glob("R*.json")) for k, v in _read(path).items()}


def name(label: str) -> str:
    roll, number = label[1:].split("-")
    return f"Roll {roll}, label {int(number)}"


def decisions(setting: str) -> dict[str, dict]:
    return {m["id"]: decide.decide(m, RECORD, LIMITS, setting) for m in MEASURED}


def check(setting: str) -> dict:
    made = decisions(setting)
    tally = score.tally({label: d["decision"] for label, d in made.items()}, ANSWERS)
    held = sorted((label for label, d in made.items() if d["decision"] == "person"),
                  key=lambda label: (-made[label]["severity"], label))
    by_id = {m["id"]: m for m in MEASURED}
    missed = [label for label, d in made.items() if d["decision"] == "pass" and ANSWERS[label]["bad"]]
    kinds = [{"name": KINDS[kind], **tally["kinds"][kind]} for kind in KINDS if kind in tally["kinds"]]
    return {
        "setting": setting,
        "passed": len(made) - len(held),
        "person": len(held),
        "total": len(made),
        **{key: tally[key] for key in ("bad", "good", "bad_passed", "good_stopped", "bound", "one_in")},
        "kinds": kinds,
        "held": [{"id": label, "name": name(label), "reason": made[label]["reason"], "box": made[label]["box"]}
                 for label in held],
        "missed": [
            {"id": label, "name": name(label),
             "reason": f"Passed, though it is bad: {KINDS[ANSWERS[label]['kind']].lower()}.",
             "box": by_id[label]["print"]["box"] if by_id[label]["print"]["score"] > 0 else None}
            for label in missed
        ],
    }


def record_csv(setting: str) -> bytes:
    """The same input gives the same file, byte for byte."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([NOTE])
    writer.writerow(["label", "roll", "decision", "reason", "measured value", "limit", "setting",
                     "artwork version", "limits version"])
    made = decisions(setting)
    for m in MEASURED:
        d = made[m["id"]]
        writer.writerow([name(m["id"]), m["roll"], "passed" if d["decision"] == "pass" else "for a person",
                         d["reason"], d["measured"], d["limit"], setting, f"TS-L7 REV {RECORD['artwork']}",
                         LIMITS["version"]])
    return out.getvalue().encode("utf-8")
