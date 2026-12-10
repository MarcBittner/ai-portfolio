"""Replays held-out replies keystroke by keystroke. A new model ships only if it saves more typing without guessing badly."""

from __future__ import annotations

import sys

from assist.complete import PhraseModel
from assist.corpus import HELD_OUT

MIN_PRECISION_PCT = 90
BASELINE = {"name": "one word of context", "order": 1, "max_words": 2}
CANDIDATES = [
    {"name": "longer guesses", "order": 4, "max_words": 8},
    {"name": "four words of context", "order": 4, "max_words": 2},
]


def replay(model: PhraseModel, replies: list[str] = HELD_OUT) -> dict:
    keys = saved = shown = right = 0
    for reply in replies:
        typed = 0
        while typed < len(reply):
            guess = model.complete(reply[:typed]) if typed else ""
            if guess:
                shown += 1
            if guess and reply[typed:].startswith(guess):
                right += 1
                saved += len(guess) - 1  # Tab itself costs one keystroke
                keys += 1
                typed += len(guess)
            else:
                keys += 1
                typed += 1
    total = sum(len(r) for r in replies)
    return {"keystrokes_saved_pct": round(100 * saved / total, 1), "accepted": right, "shown": shown,
            "precision_pct": round(100 * right / shown, 1) if shown else 0.0, "replies": len(replies)}


def _run(spec: dict) -> dict:
    return {"name": spec["name"], **replay(PhraseModel(order=spec["order"], max_words=spec["max_words"]))}


def passes(candidate: dict, baseline: dict) -> bool:
    return candidate["keystrokes_saved_pct"] >= baseline["keystrokes_saved_pct"] and candidate["precision_pct"] >= MIN_PRECISION_PCT


def report() -> dict:
    baseline = _run(BASELINE)
    candidates = [_run(c) for c in CANDIDATES]
    for c in candidates:
        c["ship"] = passes(c, baseline)
    return {"baseline": baseline, "candidates": candidates}


if __name__ == "__main__":
    result = report()
    print(result)
    # the last candidate is the one the service runs
    sys.exit(0 if result["candidates"][-1]["ship"] else 1)
