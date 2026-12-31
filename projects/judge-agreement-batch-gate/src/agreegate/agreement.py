import json
from functools import cache, lru_cache
from itertools import combinations
from pathlib import Path

import krippendorff
import numpy as np

SCALE = [-3, -2, -1, 1, 2, 3]
STEP = 5
MOST_SENT_BACK = 45


def alpha(units: list[list[int]], level: str = "ordinal", domain: list[int] = SCALE) -> float:
    """Krippendorff's alpha of units, each a list of the values its judges gave; judges may be missing."""
    width = max(map(len, units))
    data = np.full((width, len(units)), np.nan)
    for column, values in enumerate(units):
        data[: len(values), column] = values
    return float(krippendorff.alpha(reliability_data=data, level_of_measurement=level, value_domain=domain))


def gap(values: list[int]) -> float:
    """Average distance, in steps of the scale, between two judges of one comparison."""
    pairs = [abs(a - b) for a, b in combinations(values, 2)]
    return sum(pairs) / len(pairs)


def choices(item: dict) -> list[int]:
    return [j["choice"] for j in item["judges"]]


@lru_cache(maxsize=1)
def load_batch() -> list[dict]:
    items = json.loads(Path(__file__).with_name("batch.json").read_text(encoding="utf-8"))
    return [{"number": n, **item} for n, item in enumerate(items, 1)]


@lru_cache(maxsize=1)
def furthest_first() -> list[dict]:
    return sorted(load_batch(), key=lambda i: (-gap(choices(i)), i["number"]))


@cache
def score_after(sent: int) -> float:
    return alpha([choices(i) for i in furthest_first()[sent:]])


def need_to_send_back(limit: float) -> int | None:
    """Fewest comparisons, five at a time, that must leave the batch for it to reach the limit."""
    return next((n for n in range(0, MOST_SENT_BACK + 1, STEP) if score_after(n) >= limit), None)


def check(limit: float, sent: int) -> dict:
    total = len(load_batch())
    score = score_after(sent)
    furthest = [
        {
            "number": i["number"],
            "question": i["question"],
            "answer_a": i["answer_a"],
            "answer_b": i["answer_b"],
            "judges": i["judges"],
            "gap": round(gap(choices(i)), 2),
        }
        for i in furthest_first()[sent : sent + STEP]
    ]
    return {
        "verdict": "deliver" if score >= limit else "hold",
        # Rounded down, so a score shown as equal to the limit never reads "hold".
        "score": int(score * 1000) / 1000,
        "limit": limit,
        "total": total,
        "sent_back": sent,
        "kept": total - sent,
        "need_to_send_back": need_to_send_back(limit),
        "can_send_back": sent + STEP <= MOST_SENT_BACK and furthest[0]["gap"] > 0,
        "furthest": furthest,
    }
