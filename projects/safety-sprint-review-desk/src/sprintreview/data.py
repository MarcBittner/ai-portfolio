"""Invented sample rounds, generated from a fixed seed so every visitor sees the same numbers."""
import random

from .scoring import CRITERIA

REVIEWERS = {"Reviewer A": -0.55, "Reviewer B": 0.45, "Reviewer C": 0.05, "Reviewer D": -0.3, "Reviewer E": 0.35}

PROBLEMS = [
    {"id": "p1", "name": "Do refusal probes survive fine-tuning?",
     "why": "Monitors built on a probe fail silently if ordinary fine-tuning moves the direction it reads.",
     "first": "Train a linear probe on an open 2B model, fine-tune on 500 benign examples, measure the probe again.",
     "done": "Probe accuracy before and after, on a held-out set, with three seeds.",
     "compute": "One small GPU"},
    {"id": "p2", "name": "Can a weak monitor catch sabotage in code edits?",
     "why": "Teams want a cheap model to watch an expensive agent; we need to know what slips through.",
     "first": "Plant ten bugs in agent patches and score a small monitor at a fixed false alarm rate.",
     "done": "Catch rate at 1% false alarms, and the three sabotage types it misses most.",
     "compute": "API credits only"},
    {"id": "p3", "name": "Do eval scores change when a model can tell it is being tested?",
     "why": "If behaviour differs under test, a passing safety eval says little about deployment.",
     "first": "Rewrite 50 eval prompts to look like real user traffic and compare pass rates.",
     "done": "Paired pass rates with an interval, plus the cues that moved them.",
     "compute": "API credits only"},
    {"id": "p4", "name": "Sandbagging on capability evals",
     "why": "A model that underperforms on purpose would pass a capability threshold it should trip.",
     "first": "",
     "done": "A detector's hit rate on models prompted to underperform versus honest ones.",
     "compute": "One small GPU"},
    {"id": "p5", "name": "Which features explain a deception classifier?",
     "why": "",
     "first": "Load a published sparse autoencoder and list the top features on 200 labelled transcripts.",
     "done": "",
     "compute": "One small GPU"},
]

TITLES = {
    "p1": ["Refusal direction drift after LoRA", "Probe decay across fine-tune sizes", "Are refusal probes layer-stable?"],
    "p2": ["Small monitor, planted bugs", "Where a cheap code monitor goes blind", "Monitoring agent diffs at 1% alarms"],
    "p3": ["Test-awareness cues in safety evals", "Same question, two framings", "Do formats tip off the model?"],
    "p4": ["Spotting deliberate underperformance", "Sandbagging under password prompts", "Noise injection as a check"],
    "p5": ["Features behind a lie detector", "Auditing a deception classifier", "What the classifier really reads"],
}
NOTES = [
    "The headline plot has no baseline.", "Clear write-up; the limits section is better than most.",
    "Interesting negative result, worth extending.", "Sample is small for the claim made.",
    "I could rerun this from the repository.", "", "", "",
]


def _scores(rng, quality, severity):
    return {k: min(5, max(1, round(quality[k] + severity + rng.gauss(0, 0.35)))) for k in CRITERIA}


def _round(rng, number, size, lift, why_lift):
    submissions, reviews = [], []
    names = list(REVIEWERS)
    for i in range(size):
        sid = f"r{number}-{i + 1:03d}"
        problem = PROBLEMS[i % len(PROBLEMS)]["id"]
        base = rng.gauss(3.05 + lift, 0.65)
        quality = {k: base + rng.gauss(0, 0.3) for k in CRITERIA}
        quality["why"] += why_lift
        flagged = rng.random() < (0.6 if base > 3.7 else 0.12)
        submissions.append({
            "id": sid, "round": number, "problem": problem, "person": f"Participant {i + 1:03d}",
            "title": TITLES[problem][(i // len(PROBLEMS)) % 3], "intake": "Flagged" if flagged else "Not flagged",
        })
        # The first six are anchors that everyone scores, so strictness can be compared.
        panel = names if i < 6 else rng.sample(names, 2)
        split = 1.6 if i % 19 == 11 else 0.0
        for seat, name in enumerate(panel):
            reviews.append({"submission": sid, "reviewer": name, "note": rng.choice(NOTES),
                            "scores": _scores(rng, quality, REVIEWERS[name] - (split if seat else 0.0))})
    return submissions, reviews


def sample():
    rng = random.Random(29)
    old_subs, old_reviews = _round(rng, 6, 104, 0.0, 0.0)
    new_subs, new_reviews = _round(rng, 7, 112, 0.1, 0.35)
    return {"problems": [dict(p) for p in PROBLEMS], "submissions": old_subs + new_subs,
            "reviews": old_reviews + new_reviews}
