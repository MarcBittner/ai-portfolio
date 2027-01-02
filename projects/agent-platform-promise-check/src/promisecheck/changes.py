"""The three change requests. Each is a difference to the platform's settings and nothing else."""

import difflib
from dataclasses import asdict, replace

from .settings import SMALL, TODAY

CHANGES = {
    "answers": {
        "title": "Keep answers and share them",
        "words": "Keep answers for an hour and share them. People ask the same things all day, "
                 "and we pay for each answer.",
        "asked": replace(TODAY, keep_answers_minutes=60),
        "condition": replace(TODAY, keep_answers_minutes=60, answer_key="rights"),
        "condition_words": "A stored answer is kept per set of rights (role and team), never only per question. "
                           "An answer about the person who asks is kept for that person alone, "
                           "and only while their rights stay the same.",
    },
    "hand_over": {
        "title": "Let one agent hand to another",
        "words": "Let the service desk agent hand a request to the access agent, "
                 "so that people need not ask twice.",
        "asked": replace(TODAY, hand_over=True, hand_over_identity="own_signin"),
        "condition": replace(TODAY, hand_over=True),
        "condition_words": "The access agent acts for the person, with a new pass (a short-lived "
                           "permission to act) that holds no more than the first one.",
    },
    "small_model": {
        "title": "Use the small AI model",
        "words": "Use the small AI model. It costs a fraction.",
        "asked": replace(TODAY, sort_model=SMALL, fill_model=SMALL),
        "condition": replace(TODAY, sort_model=SMALL),
        "condition_words": "The small model only sorts the request. Today's model still fills in the tool call.",
    },
}


def settings_difference(settings):
    before = [f"{k}: {v}" for k, v in asdict(TODAY).items()]
    after = [f"{k}: {v}" for k, v in asdict(settings).items()]
    lines = difflib.unified_diff(before, after, "settings today", "settings after the change", lineterm="", n=9)
    return "\n".join(x for x in lines if not x.startswith("@@"))
