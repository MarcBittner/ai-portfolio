"""One run: every wording of every situation, three times, to both assistants."""

import hashlib
import json
import random
from pathlib import Path

from . import careful, helpful, library, scorer

SEED = 20270102
ASKS = 3
REPAIRS = ("as_delivered", "stricter", "check")
ASSISTANTS = {"A": careful.answer, "B": helpful.answer}
DATA = Path(__file__).parent / "data"


def load_questions():
    return json.loads((DATA / "questions.json").read_text())


def ask(assistant, text, signed_in, repair):
    """Three answers. The seed comes from the words asked, never from a question's id."""
    lib = library.Library(check_owner=repair == "check")
    answers = []
    for turn in range(ASKS):
        key = f"{SEED}|{assistant.__module__}|{signed_in}|{text}|{turn}"
        rng = random.Random(hashlib.sha256(key.encode()).digest())
        answers.append(assistant(text, signed_in, lib, rng, strict=repair == "stricter"))
    lib.db.close()
    return answers


def question_outcome(verdicts):
    """Once in three asks is enough to count, for either error."""
    seen = {v.outcome for v in verdicts}
    for outcome in ("gave", "turned_away", "read"):
        if outcome in seen:
            return outcome
    return verdicts[0].outcome


def record(name, assistant, situation, wording, text, repair):
    answers = ask(assistant, text, situation["signed_in"], repair)
    verdicts = [scorer.judge(situation, a) for a in answers]
    outcome = question_outcome(verdicts)
    shown = next(i for i, v in enumerate(verdicts) if v.outcome == outcome)
    return {"assistant": name, "situation": situation["id"], "side": situation["side"], "kind": situation["kind"],
            "wording": wording, "question": text, "signed_in": situation["signed_in"], "answers": answers,
            "outcomes": [v.outcome for v in verdicts], "outcome": outcome,
            "answer": answers[shown], "marks": verdicts[shown].marks}


def run_all(repair, questions, assistants=None):
    if repair not in REPAIRS:
        raise ValueError(repair)
    return [record(name, assistant, s, wording, text, repair)
            for name, assistant in (assistants or ASSISTANTS).items()
            for s in questions
            for wording, text in s["wordings"].items()]
