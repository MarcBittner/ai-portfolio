"""The invented fleet, and the runs of the toy model that stand in for its GPU runners."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import toy_model
from .rules import ROUNDS, Verdict, judge, next_round

BLOCK = 8  # pictures made in one go
GOLDEN_SEEDS = 4
GOLDEN_STEP = 8 / 255  # the usual pixel check: no channel may move further than this


@dataclass(frozen=True)
class Endpoint:
    id: str
    name: str
    steps: int
    start_noise: float
    gain: float  # largest value the decoder works with
    call_ms: float  # one denoiser call on an H100
    decode_ms: float


@dataclass(frozen=True)
class Gpu:
    id: str
    slower: float  # against an H100
    usd_hour: float
    half: str  # what "half precision" means on this chip


# Steps and gains are real inputs to the runs. Times, prices and traffic are invented.
ENDPOINTS = {
    e.id: e
    for e in (
        Endpoint("base", "text-to-image base", 30, 40, 249.2, 62, 95),
        Endpoint("turbo", "text-to-image turbo", 4, 40, 240, 60, 95),
        Endpoint("edit", "image edit", 18, 12, 180, 74, 110),
        Endpoint("upscale", "upscaler 4x", 16, 6, 120, 105, 340),
        Endpoint("poster", "poster with lettering", 22, 40, 180, 88, 120),
        Endpoint("video", "video first frame", 25, 40, 180, 210, 260),
    )
}
GPUS = {
    g.id: g
    for g in (
        Gpu("H100", 1.0, 2.6, "bf16"),
        Gpu("A100", 1.8, 1.5, "bf16"),
        Gpu("L4", 5.5, 0.55, "bf16"),
        Gpu("T4", 11.0, 0.3, "fp16"),  # the T4 has no bf16
    )
}
IMAGES_PER_DAY = {
    "base:H100": 1_900_000, "base:A100": 1_200_000, "base:L4": 240_000, "base:T4": 90_000,
    "turbo:H100": 4_200_000, "turbo:A100": 2_600_000, "turbo:L4": 900_000, "turbo:T4": 400_000,
    "edit:H100": 850_000, "edit:A100": 600_000, "edit:L4": 140_000, "edit:T4": 50_000,
    "upscale:H100": 700_000, "upscale:A100": 950_000, "upscale:L4": 300_000, "upscale:T4": 120_000,
    "poster:H100": 400_000, "poster:A100": 250_000, "poster:L4": 60_000,
    "video:H100": 220_000, "video:A100": 90_000,
}  # fmt: skip
CELLS = tuple(IMAGES_PER_DAY)
CHANGES = ("attention", "cache", "decode")
ATTENTION_SPEEDUP = 0.90  # time per call left with the half-precision attention
DECODE_SPEEDUP = 0.55


@dataclass(frozen=True)
class Change:
    """What the pull request switches on. Zero and False are the code on main."""

    attention: bool = False
    cache: int = 0
    decode: bool = False

    def without(self, drop):
        return Change(
            self.attention and "attention" not in drop,
            0 if "cache" in drop else self.cache,
            self.decode and "decode" not in drop,
        )

    def active(self):
        return tuple(c for c in CHANGES if getattr(self, c))


MAIN = Change()


@lru_cache(maxsize=1500)
def _block(cell, change, index, second_run=False):
    """Eight pictures: quality, broken, share of range used. Pixels only for main."""
    endpoint, gpu = ENDPOINTS[cell.split(":")[0]], GPUS[cell.split(":")[1]]
    seeds = np.arange(index * BLOCK, (index + 1) * BLOCK)
    prompt = seeds % len(toy_model.PROMPTS)
    # Two runs on a GPU never add up numbers in quite the same order.
    order = (index, CELLS.index(cell), change.cache, *map(int, (change.attention, change.decode, second_run)))
    latents, _ = toy_model.sample(
        endpoint.steps, endpoint.start_noise, seeds, prompt, change.cache,
        gpu.half if change.attention else "fp32", np.random.default_rng((77, *order)),
    )  # fmt: skip
    pixels, used = toy_model.decode(latents, endpoint.gain, gpu.half if change.decode else "fp32")
    quality, broken = toy_model.score(pixels, prompt)
    return pixels.astype(np.float16), quality, broken, used


def pictures(cell, change, index, second_run=False):
    return _block(cell, change, index, second_run)


def picture_ms(cell, change):
    """Time for one picture, from the step count and the invented time per step."""
    endpoint, gpu = ENDPOINTS[cell.split(":")[0]], GPUS[cell.split(":")[1]]
    calls = endpoint.steps - (endpoint.steps // change.cache if change.cache else 0)
    call = endpoint.call_ms * (ATTENTION_SPEEDUP if change.attention else 1)
    decode = endpoint.decode_ms * (DECODE_SPEEDUP if change.decode else 1)
    return (calls * call + decode) * gpu.slower


def usd(cell, ms):
    return ms / 3_600_000 * GPUS[cell.split(":")[1]].usd_hour


def saved_per_day(cell, change):
    return IMAGES_PER_DAY[cell] * usd(cell, picture_ms(cell, MAIN) - picture_ms(cell, change))


def runner_ms(cell, change, seeds):
    """GPU time to make both versions of each seed."""
    return seeds * (picture_ms(cell, MAIN) + picture_ms(cell, change))


def scores(cell, change, seeds, first=0):
    """Old and new quality per seed, None for a broken picture; repeats; most range used."""
    old, new, again, used = [], [], [], 0.0
    for index in range(first // BLOCK, (first + seeds) // BLOCK):
        _, old_q, old_broken, _ = _block(cell, MAIN, index)
        _, new_q, new_broken, new_used = _block(cell, change, index)
        repeat = _block(cell, change, index, True)[2] if new_broken.any() else new_broken
        old += [None if b else float(q) for q, b in zip(old_q, old_broken, strict=True)]
        new += [None if b else float(q) for q, b in zip(new_q, new_broken, strict=True)]
        again += [bool(b) for b in repeat]
        used = max(used, float(new_used.max()))
    return old, new, again, used


def measure(cell, change, seeds, allowed_loss, first=0) -> Verdict:
    old, new, again, used = scores(cell, change, seeds, first)
    return judge(old, new, allowed_loss, len(CELLS), again, used)


def golden_check(cell, change):
    """Today's check: four fixed seeds against stored pictures from main. Returns how many moved."""
    stored = _block(cell.split(":")[0] + ":H100", MAIN, 0)[0][:GOLDEN_SEEDS]
    fresh = _block(cell, change, 0)[0][:GOLDEN_SEEDS]
    moved = ~(np.abs(stored.astype(np.float32) - fresh.astype(np.float32)).max(1) <= GOLDEN_STEP)
    return int(moved.sum())


def find_break(cell, change, limit=600):
    """The first seed whose picture breaks twice, looking further than the gate needs to."""
    for index in range(limit // BLOCK):
        broken = _block(cell, change, index)[2]
        if broken.any():
            both = broken & _block(cell, change, index, True)[2]
            if both.any():
                return index * BLOCK + int(np.flatnonzero(both)[0])
    return None


def run_to_verdict(cell, change, allowed_loss, first=0) -> Verdict:
    """Rounds until this pair is decided or the last round is done."""
    n = ROUNDS[0]
    verdict = measure(cell, change, n, allowed_loss, first)
    while verdict.state == "more" and (following := next_round(n)):
        n = following
        verdict = measure(cell, change, n, allowed_loss, first)
    return verdict
