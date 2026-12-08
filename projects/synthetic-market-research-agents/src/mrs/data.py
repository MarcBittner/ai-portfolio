"""Synthetic respondent pool, codebook and the interview script. All data is fictional."""

import random
from dataclasses import dataclass

SEGMENTS = {
    "busy_parent": 0.26, "young_professional": 0.28, "student": 0.14,
    "remote_worker": 0.20, "retiree": 0.12,
}
THEMES = ["price", "convenience", "quality", "variety", "health", "flexibility"]

CODEBOOK = {
    "price": ["expensive", "cheap", "afford", "budget", "cost", "pricey", "worth the money", "too much"],
    "convenience": ["save time", "convenien", "busy", "quick", "effort", "no planning", "shopping trip"],
    "quality": ["fresh", "quality", "taste", "ingredient", "tastes", "spoil"],
    "variety": ["variety", "boring", "same meals", "new recipes", "choice", "repeat"],
    "health": ["healthy", "calorie", "nutrition", "diet", "allerg", "portion"],
    "flexibility": ["cancel", "skip", "pause", "commit", "contract", "lock"],
}

QUESTIONS = [
    "Walk me through how you get dinner on a typical weeknight.",
    "A weeknight plan with 3 meals a week is proposed at the study price. What is your first reaction?",
    "What is the most you would pay per month for it, and what would stop you subscribing?",
]

CLEAR = {
    "price": ["Honestly the cost is what stops me; anything pricey and I walk away.",
              "I watch my budget closely, it has to be worth the money."],
    "convenience": ["What I need is to save time, no planning and no shopping trip.",
                    "I am busy all week, quick and low effort wins."],
    "quality": ["Fresh ingredients matter most; if it arrives tired I am out.",
                "The taste and quality have to be there or I never start."],
    "variety": ["I get bored fast; if it is the same meals every week I am done.",
                "New recipes and real choice are the draw for me."],
    "health": ["I follow a diet and count calories, portion sizes matter.",
               "Nutrition and allergies come first for me."],
    "flexibility": ["I will not commit; I need to skip or pause any week and cancel in one click.",
                    "Locking into a contract is a no."],
}
VAGUE = [
    "Hard to say, it depends on the week really.",
    "Meh. I would have to see it. Not sure what would tip it.",
    "Honestly I have not thought about it that much, maybe.",
    "It is fine I guess, my partner decides these things.",
]


@dataclass(frozen=True)
class Respondent:
    id: str
    segment: str
    age: int
    income: str
    theme: str
    wtp: float
    vague: bool


_THEME_BY_SEGMENT = {
    "busy_parent": ["convenience", "convenience", "price", "health", "flexibility"],
    "young_professional": ["convenience", "variety", "quality", "price", "flexibility"],
    "student": ["price", "price", "price", "convenience", "variety"],
    "remote_worker": ["variety", "quality", "convenience", "flexibility", "price"],
    "retiree": ["health", "quality", "price", "flexibility", "health"],
}
_WTP_BASE = {"busy_parent": 17, "young_professional": 15, "student": 9,
             "remote_worker": 14, "retiree": 12}
_AGE = {"busy_parent": (31, 46), "young_professional": (24, 34), "student": (18, 24),
        "remote_worker": (27, 49), "retiree": (63, 78)}
_INCOME = {"busy_parent": "mid", "young_professional": "high", "student": "low",
           "remote_worker": "mid", "retiree": "mid"}


def build_pool(size_per_segment: int = 14, seed: int = 7) -> list[Respondent]:
    rng = random.Random(seed)
    pool: list[Respondent] = []
    i = 1
    for seg in SEGMENTS:
        for _ in range(size_per_segment):
            lo, hi = _AGE[seg]
            pool.append(Respondent(
                id=f"R{i:02d}", segment=seg, age=rng.randint(lo, hi), income=_INCOME[seg],
                theme=rng.choice(_THEME_BY_SEGMENT[seg]),
                wtp=round(_WTP_BASE[seg] * rng.uniform(0.7, 1.35), 2),
                vague=rng.random() < 0.18,
            ))
            i += 1
    return pool
