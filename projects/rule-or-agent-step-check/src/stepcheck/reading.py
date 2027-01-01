"""The saved reading of the plain sentences into steps, checked against the text and the log."""

import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent


def story():
    return (HERE / "story.txt").read_text().strip()


def check(read, steps):
    text = story()
    if [r.get("activity") for r in read] != [s.id for s in steps]:
        raise ValueError("The reading does not name each log activity once, in the log's order.")
    previous = None
    for row, step in zip(read, steps):
        sentence = row.get("sentence", "")
        if not sentence or sentence not in text:
            raise ValueError(f"Not a sentence of the text: {sentence!r}")
        most = Counter(c["person"] for c in step.cases).most_common(1)[0][0]
        if row.get("who") != most or row["who"] not in sentence:
            raise ValueError(f"The log and the sentence do not agree on who does {step.name}.")
        if row.get("after") != previous:
            raise ValueError(f"Wrong step before {step.name}.")
        previous = step.id


def load(steps):
    saved = json.loads((HERE / "recorded_reading.json").read_text())
    check(saved["steps"], steps)
    return saved
