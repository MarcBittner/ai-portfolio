"""Made-up releases and their upload traffic. What happens to each upload comes from the saved answers of a real PHP."""

import json
import random
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "data"
MINUTES = 120
SEED = 1042
MIXES = {"short clips": {1: 30, 5: 35, 12: 20, 30: 10, 40: 3, 70: 2}, "long clips": {1: 10, 5: 15, 12: 30, 30: 25, 40: 15, 70: 5}}
ALL_UPLOADS = {"quiet": 15, "busy": 40}
NEW_SHARE = 0.1
MOST_NEW_A_MINUTE = 8
HEADLINE = {"id": "saturday", "version": "no-site-ini", "hour": "busy", "mix": "short clips", "phones": 0.0, "blip": None}


@cache
def recorded() -> dict:
    return json.loads((DATA / "answers.json").read_text())


@cache
def answer_table() -> dict:
    return {(a["version"], a["file"]): a for a in recorded()["answers"]}


def own_mistake(mb: int, kind: str) -> bool:
    """Judged from the request alone (file name and announced length), so no version of the code can change it."""
    return kind not in ("mp4", "mov") or mb > recorded()["site_limit_mb"]


def loses_videos(version: str) -> bool:
    return any(not a["saved"] for a in recorded()["answers"] if a["version"] == version and not a["cut"] and not own_mistake(a["bytes"] >> 20, a["kind"]))


def make_specs() -> list[dict]:
    """The 60 saved releases: 30 that lose videos and 30 that do not, 10 of each kept aside."""
    rng = random.Random(SEED)
    versions = [v for v in recorded()["versions"] if v != "live"]
    bad = [v for v in versions if loses_videos(v)]
    good = [v for v in versions if not loses_videos(v)]
    specs = []
    for i in range(60):
        losing = i < 30
        n = i % 30
        blip = None
        if not losing and n % 3 == 0:
            blip = {"start": rng.randrange(10, 100), "minutes": rng.choice([1, 2, 2, 3]), "like": "not-writable" if n % 2 == 0 else "code-error"}
        specs.append({
            "id": f"r{i:02d}",
            "version": (bad if losing else good)[n % len(bad if losing else good)],
            "hour": rng.choice(["quiet", "busy"]),
            "mix": rng.choice(list(MIXES)),
            "phones": rng.choice([0.005, 0.01, 0.02, 0.08, 0.12]),
            "blip": blip,
            "bad": losing,
        })
    aside = set(rng.sample(range(30), 10)) | set(rng.sample(range(30, 60), 10))
    for i, spec in enumerate(specs):
        spec["held_out"] = i in aside
    return specs


@cache
def saved_releases() -> tuple[dict, ...]:
    return tuple(json.loads((DATA / "releases.json").read_text()))


@dataclass(frozen=True)
class Upload:
    athlete: int
    mb: int
    kind: str
    answer: dict
    own_mistake: bool

    @property
    def lost(self) -> bool:
        return not self.answer["saved"] and not self.own_mistake


@dataclass(frozen=True)
class Minute:
    new: tuple[Upload, ...]
    old_tries: int
    old_lost: int


@cache
def _traffic(key: str) -> tuple[Minute, ...]:
    spec = json.loads(key)
    rng = random.Random(f"{SEED}:{spec['id']}")
    sizes, weights = zip(*MIXES[spec["mix"]].items(), strict=True)
    athletes = iter(rng.sample(range(1000, 10000), 9000))
    table = answer_table()
    minutes = []
    for minute in range(MINUTES):
        total = sum(rng.random() < ALL_UPLOADS[spec["hour"]] / 60 for _ in range(60))
        on_new = min(sum(rng.random() < NEW_SHARE for _ in range(total)), MOST_NEW_A_MINUTE)
        blip = spec["blip"]
        version = blip["like"] if blip and blip["start"] <= minute < blip["start"] + blip["minutes"] else spec["version"]
        uploads = []
        for _ in range(on_new):
            mb = rng.choices(sizes, weights)[0]
            kind = rng.choice(["mp4", "mov"])
            name = f"clip-{mb}mb.{kind}"
            if rng.random() < 0.01:
                mb, kind, name = 0, "txt", "notes.txt"
            mistake = own_mistake(mb, kind)
            if not mistake and rng.random() < spec["phones"]:
                name = "broken.mp4"
            uploads.append(Upload(next(athletes), mb, kind, table[(version, name)], mistake))
        old = total - on_new
        minutes.append(Minute(tuple(uploads), old, sum(rng.random() < spec["phones"] for _ in range(old))))
    return tuple(minutes)


def traffic(spec: dict) -> tuple[Minute, ...]:
    return _traffic(json.dumps(spec, sort_keys=True))
