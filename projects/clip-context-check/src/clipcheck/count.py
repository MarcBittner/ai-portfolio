"""Runs the decision and the word list over the labelled cuts. Nothing here is typed in by hand."""

import json

from .decide import WAYS, judge
from .store import LINKS
from .talks import DATA, TALKS, clock
from .words import TERMS, risky

CUTS = json.loads((DATA / "cuts.json").read_text())
NAMES = {**WAYS, "promise": "a promise of returns"}


def run_count() -> dict:
    wrong, baseline = [], {"let_through": 0, "held_for_nothing": 0}
    ways = {w: {"name": name, "unfair": 0, "let_through": 0, "held_for_nothing": 0} for w, name in NAMES.items()}
    for cut in CUTS:
        talk = TALKS[cut["talk"]]
        result = judge(talk, LINKS[talk.id], cut["start"], cut["end"])
        held = result["status"] != "fair"
        if not cut["fair"]:
            ways[cut["way"]]["unfair"] += 1
        if held == cut["fair"]:
            # A wrong hold is counted under the name the tool gave it.
            if cut["fair"]:
                said = result["missing"][0]["way"] if result["missing"] else "promise"
                ways[said]["held_for_nothing"] += 1
            else:
                ways[cut["way"]]["let_through"] += 1
            at = f"{clock(talk.sentence(cut['start'])['start'])} to {clock(talk.sentence(cut['end'])['end'])}"
            wrong.append({"talk": talk.title, "at": at, "fair": cut["fair"],
                          "text": result["text"], "why": cut["why"],
                          "got": "held" if held else "passed as fair"})
        word_held = bool(risky(result["text"]))
        if word_held == cut["fair"]:
            baseline["held_for_nothing" if cut["fair"] else "let_through"] += 1
    return {"cuts": len(CUTS), "fair": sum(c["fair"] for c in CUTS), "unfair": sum(not c["fair"] for c in CUTS),
            "tool": {"let_through": sum(not w["fair"] for w in wrong),
                     "held_for_nothing": sum(w["fair"] for w in wrong), "wrong": wrong, "ways": list(ways.values())},
            "words": {**baseline, "terms": len(TERMS)}}
