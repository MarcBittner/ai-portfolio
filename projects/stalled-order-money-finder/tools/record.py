"""Make the recorded note readings. Run once while building, from the project folder.

python tools/record.py labels   draws the 60 notes to label (before any model reads them)
python tools/record.py read     asks a Claude model about every note and saves its answers
"""

import json
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from stalled.data import ORDERS  # noqa: E402
from stalled.reader import RECORDED, batches, parse, prompt_for  # noqa: E402


def draw():
    stuck = [o for o in ORDERS if o.note]
    return sorted(random.Random(7).sample(stuck, 60), key=lambda o: o.number)


def read():
    answers = {}
    for notes in batches([o.note for o in ORDERS if o.note]):
        out = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""],
            input=prompt_for(notes), capture_output=True, text=True, check=True, timeout=600,
        ).stdout
        got = parse(out, notes)
        print(f"{len(got)}/{len(notes)} answered", flush=True)
        answers.update(got)
    (RECORDED / "readings.json").write_text(json.dumps(answers, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["labels"]:
        for o in draw():
            print(json.dumps({"order": o.number, "note": o.note, "label": o.truth}))
    else:
        read()
