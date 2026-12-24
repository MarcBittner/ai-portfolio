"""The sample: the log, what each retriever hands over, and the 20 slots the ranker fills from it."""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(__file__).parent / "data"
INFO = json.loads((DATA / "runs.json").read_text())
B = dict(np.load(DATA / "board.npz"))
SLOTS, PEOPLE, PINS = INFO["slots"], INFO["people"], INFO["pins"]
RUNS = {r["key"]: r for r in INFO["runs"]}
DEPTHS = (50, 100, 200)
EVEN_CHANCE = INFO["explore"] * SLOTS / PINS


def ranker(x: np.ndarray) -> np.ndarray:
    """The PyTorch ranker's forward pass. A test holds it against answers that PyTorch gave."""
    hidden = np.maximum(x @ B["ranker_0_weight"].T + B["ranker_0_bias"], 0)
    return (hidden @ B["ranker_2_weight"].T + B["ranker_2_bias"])[..., 0]


def ranker_inputs(pins: np.ndarray) -> np.ndarray:
    match = np.einsum("pd,pkd->pk", B["taste"], B["content"][pins])
    followed = (B["follows"][:, None, :] == B["topic"][pins][..., None]).any(-1)
    return np.stack([match, followed, np.log1p(B["popularity"][pins]) / 4, B["fresh"][pins]], -1).astype(np.float32)


@lru_cache(maxsize=40)
def serve(run: str, beside: bool, depth: int) -> tuple[np.ndarray, np.ndarray]:
    """Candidates and filled slots per person. Beside production, each of the two hands over half the candidates."""
    if beside and run != "production":
        half = depth // 2
        found = np.concatenate([B["list_production"][:, :half], B[f"list_{run}"][:, :half]], 1)
        twice = np.zeros(found.shape, bool)
        twice[:, half:] = (found[:, half:, None] == found[:, None, :half]).any(-1)
    else:
        found = B[f"list_{run}"][:, :depth]
        twice = np.zeros(found.shape, bool)
    score = np.where(twice, -np.inf, ranker(ranker_inputs(found)))
    best = np.argsort(-score, 1, kind="stable")[:, :SLOTS]
    return found, np.take_along_axis(found, best, 1)


@lru_cache(maxsize=40)
def flags(run: str, beside: bool, depth: int) -> tuple[np.ndarray, np.ndarray]:
    """For each save in the log: was the pin among the candidates, and did it get a slot?"""
    found, slots = serve(run, beside, depth)
    who, pin = B["log_person"], B["log_pin"][:, None]
    return (found[who] == pin).any(1), (slots[who] == pin).any(1)


@lru_cache(maxsize=40)
def swapped(run: str, beside: bool, depth: int) -> float:
    """Slots out of 20 that hold another pin than production's."""
    now, new = serve("production", False, depth)[1], serve(run, beside, depth)[1]
    return float(SLOTS - (now[:, :, None] == new[:, None, :]).any(-1).sum(1).mean())


@lru_cache(maxsize=1)
def slices() -> dict[str, np.ndarray]:
    fresh = B["fresh"][B["log_pin"]]
    few = B["history"][B["log_person"]] < np.median(B["history"])
    return {"Fresh pins, under a week old": fresh, "Older pins": ~fresh,
            "People with few past saves": few, "People with many past saves": ~few}


def rows(days: int) -> np.ndarray:
    return B["log_day"] < days
