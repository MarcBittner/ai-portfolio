"""An invented corpus: spoken replies, who heard them, and how they reacted."""

import math
import random

CONTEXTS = {
    "good news": {"pitch_range": 0.22, "rate": 1.15, "gain": 1.1, "pause": 0.12},
    "bad news": {"pitch_range": 0.07, "rate": 0.82, "gain": 0.75, "pause": 0.42},
    "fixing a problem": {"pitch_range": 0.11, "rate": 0.98, "gain": 1.0, "pause": 0.25},
    "a joke": {"pitch_range": 0.26, "rate": 1.02, "gain": 1.05, "pause": 0.50},
}
SPREAD = {"pitch_range": 0.09, "rate": 0.20, "gain": 0.25, "pause": 0.16}

LINES = {
    "good news": [("I got the job!", "That is wonderful. You worked so hard for this."),
                  ("The scan came back clear.", "Oh, what a relief. I am so glad.")],
    "bad news": [("My dog died this morning.", "I am so sorry. Do you want to tell me about him?"),
                 ("They cancelled my visa.", "That is a hard thing to hear. I am here with you.")],
    "fixing a problem": [("The app keeps logging me out.", "Let us check one setting together first."),
                         ("My order never arrived.", "I can see it. I will send a new one today.")],
    "a joke": [("Why did the scarecrow get promoted?", "Go on. Was he outstanding in his field?"),
               ("I tried to catch fog yesterday.", "And let me guess. You mist.")],
}

POSITIVE = ["laughed", "smiled", "said mm-hm", "leaned in"]
NEGATIVE = ["cut it off", "said sorry, what?", "went quiet"]
REACTIONS = POSITIVE + NEGATIVE

N_SCENES = 200
N_TEST = 50
TAKES = 4
N_LISTENERS = 60
N_CARELESS = 10
PAIRS_PER_SCENE = 14


def clips(seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    out = []
    names = list(CONTEXTS)
    for scene in range(N_SCENES):
        context = names[scene % len(names)]
        ideal = CONTEXTS[context]
        voice = rng.uniform(110, 240)
        for take in range(TAKES):
            spec = {k: max(0.02, rng.gauss(ideal[k], SPREAD[k])) for k in ideal}
            quality = -sum(((spec[k] - ideal[k]) / SPREAD[k]) ** 2 for k in ideal) / len(ideal)
            spec["pitch"] = voice * rng.uniform(0.95, 1.05)
            fault = rng.random()
            if fault < 0.03:
                spec["gain"] = 14.0
                quality = -4.0
            elif fault < 0.05:
                spec["gain"] = 0.04
                quality = -4.0
            out.append({"id": len(out), "scene": scene, "take": take, "context": context,
                        "spec": spec, "quality": quality, "seed": seed * 100000 + len(out)})
    return out


def test_scenes() -> set[int]:
    return set(range(N_SCENES - N_TEST, N_SCENES))


def _react(rng: random.Random, quality: float, habit: float, context: str) -> list[str]:
    like = 1 / (1 + math.exp(-2.6 * (quality + 0.9)))
    seen = []
    for name in POSITIVE:
        rate = 0.75 * like
        if name == "laughed":
            rate *= 0.9 if context == "a joke" else 0.1 if context == "bad news" else 0.4
        if rng.random() < min(0.95, rate * habit):
            seen.append(name)
    for name in NEGATIVE:
        if rng.random() < min(0.9, 0.45 * (1 - like) * (2 - habit)):
            seen.append(name)
    return seen


def listening(all_clips: list[dict], seed: int = 7) -> list[dict]:
    """Each event is one listener hearing two takes of the same scene."""
    rng = random.Random(seed + 1)
    habits = [rng.uniform(0.45, 1.5) for _ in range(N_LISTENERS)]
    careless = set(range(N_CARELESS))
    events = []
    for scene in range(N_SCENES):
        takes = all_clips[scene * TAKES : (scene + 1) * TAKES]
        for _ in range(PAIRS_PER_SCENE):
            who = rng.randrange(N_LISTENERS)
            a, b = rng.sample(takes, 2)
            if who in careless:
                # Reacts to everything, loudest take or not, whatever the delivery.
                loud = [c["spec"]["gain"] for c in (a, b)]
                seen = [[r for r in POSITIVE if rng.random() < (0.97 if g == max(loud) else 0.7)] for g in loud]
            else:
                seen = [_react(rng, c["quality"], habits[who], c["context"]) for c in (a, b)]
            events.append({"listener": who, "scene": scene, "a": a["id"], "b": b["id"], "ra": seen[0], "rb": seen[1]})
    return events


def panel(all_clips: list[dict], seed: int = 7) -> list[tuple[int, int, int]]:
    """Direct choices on held-out scenes: (winner, loser, scene), three noisy judges by majority."""
    rng = random.Random(seed + 2)
    out = []
    for scene in sorted(test_scenes()):
        takes = all_clips[scene * TAKES : (scene + 1) * TAKES]
        for i in range(TAKES):
            for j in range(i + 1, TAKES):
                a, b = takes[i], takes[j]
                votes = sum(a["quality"] + rng.gauss(0, 0.25) > b["quality"] + rng.gauss(0, 0.25) for _ in range(3))
                win, lose = (a, b) if votes >= 2 else (b, a)
                out.append((win["id"], lose["id"], scene))
    return out
