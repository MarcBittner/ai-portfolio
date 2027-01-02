"""The made-up calls and interpreters. Drawn once with a fixed seed and saved as data/calls.json."""

import json
import math
import random
from pathlib import Path

DATA = Path(__file__).parent / "data"
SEED = 20270101
LOADS = {"today": 1, "twice": 2, "three": 3}
LANGUAGES = [  # name, share of callers, interpreters whose first language it is
    ("Spanish", 0.56, 27),
    ("Mandarin", 0.10, 7),
    ("Vietnamese", 0.08, 6),
    ("Arabic", 0.08, 6),
    ("Russian", 0.06, 5),
    ("Portuguese", 0.07, 5),
    ("Haitian Creole", 0.03, 2),
    ("Somali", 0.02, 2),
]
SECOND_LANGUAGES = {
    "Spanish": ["Portuguese"],
    "Portuguese": ["Spanish"],
    "Arabic": ["Somali"],
    "Somali": ["Arabic"],
    "Haitian Creole": ["Spanish"],
    "Mandarin": ["Vietnamese"],
    "Vietnamese": ["Mandarin"],
    "Russian": ["Spanish"],
}
SECONDS = 600
PER_SET = 230
BURST = 7  # callers of each set who ring within the four seconds before the crash


def _arrival(rng):
    # A rush: quiet at first, the peak in the middle, still busy at the end.
    while True:
        t = rng.uniform(0, SECONDS - 5)
        weight = 0.45 + 0.55 * math.exp(-(((t - 320) / 150) ** 2))
        if rng.random() < weight:
            return t


def _call(rng, arrive):
    lang = rng.choices([row[0] for row in LANGUAGES], [row[1] for row in LANGUAGES])[0]
    talk = min(240.0, max(20.0, rng.lognormvariate(math.log(52), 0.55)))
    patience = 20 + rng.expovariate(1 / 120)
    return {"arrive": round(arrive, 2), "lang": lang, "talk": round(talk, 1), "patience": round(patience, 1)}


def make_calls(seed=SEED):
    """Three sets of calls. A load of n uses the first n sets, so a smaller load is part of a larger one."""
    calls = []
    for part in range(3):
        rng = random.Random(f"{seed}:{part}")
        times = [_arrival(rng) for _ in range(PER_SET - BURST)] + [rng.uniform(296, 299.5) for _ in range(BURST)]
        for n, t in enumerate(sorted(times)):
            calls.append({"id": part * PER_SET + n + 1, "set": part + 1, **_call(rng, t)})
    return calls


def make_interpreters(seed=SEED):
    rng = random.Random(f"{seed}:interpreters")
    people = []
    for lang, _, count in LANGUAGES:
        for _ in range(count):
            people.append([lang])
    for n, langs in enumerate(people):
        if rng.random() < 0.3 or langs[0] in ("Haitian Creole", "Somali"):
            langs.append(rng.choice(SECOND_LANGUAGES[langs[0]]))
        if n % 13 == 5:
            third = "Portuguese" if "Portuguese" not in langs else "Russian"
            langs.append(third)
    rng.shuffle(people)
    out = [{"id": n + 1, "langs": langs, "idle_since": -round(rng.uniform(1, 400), 2), "off_at": None}
           for n, langs in enumerate(people)]
    # Three shifts end during the rush.
    for person, off_at in zip(rng.sample(out, 3), (262.0, 341.0, 418.0), strict=True):
        person["off_at"] = off_at
    return out


def load(load_name, data=None):
    data = data or json.loads((DATA / "calls.json").read_text())
    sets = LOADS[load_name]
    return [c for c in data["calls"] if c["set"] <= sets], data["interpreters"]


def main():
    DATA.mkdir(exist_ok=True)
    body = {"seed": SEED, "note": "Made-up calls and interpreters.", "calls": make_calls(),
            "interpreters": make_interpreters()}
    (DATA / "calls.json").write_text(json.dumps(body, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
