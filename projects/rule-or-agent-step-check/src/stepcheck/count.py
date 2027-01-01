"""80 made-up steps whose nature is known because of how they are made: 40 to set limits, 40 to count.

Run `python -m stepcheck.count` to write count.json again.
"""

import json
import random
from pathlib import Path

from .data import VALUES
from .judge import Step, judge, pays_back

FILE = Path(__file__).with_name("count.json")
SEED = 7
ALLOWED = 3
TRUTH = {"fields": "rule", "text": "agent", "disagree": "redesign", "leave": "leave"}
JUDGMENT_WORDS = ("decides", "judges", "assesses", "reviews", "evaluates", "chooses", "picks", "grades")
PLAIN_WORDS = ("checks", "enters", "records", "matches", "sets", "sends")
OBJECTS = ("the queue", "the deposit", "the pickup window", "the listing tag", "the payout hold", "the photo set",
           "the buyer notice", "the fee band", "the lot label", "the return request")
CATEGORIES = ["vehicle", "machinery", "furniture", "electronics"]


def row(rng, i, note_class):
    return {"category": rng.choice(CATEGORIES), "value_usd": rng.choice(VALUES),
            "quantity": rng.choice([1, 2, 5, 10, 25]), "age_years": rng.choice([1, 3, 5, 8, 12]),
            "powers_on": rng.choice(["yes", "no"]), "note": f"note {note_class} {i}", "class": note_class}


def field_policy(rng, lopsided):
    if lopsided:
        return lambda r, shift: r["value_usd"] > 12000
    limit = rng.choice([900, 1500, 2500, 3500])
    category = rng.choice(CATEGORIES)
    return rng.choice([
        lambda r, shift: r["value_usd"] > limit * shift,
        lambda r, shift: r["quantity"] >= (10 if shift == 1 else 5),
        lambda r, shift: r["age_years"] > (5 if shift == 1 else 3),
        lambda r, shift: r["value_usd"] > limit * shift and r["category"] == category,
        lambda r, shift: r["value_usd"] > limit * shift or r["category"] == category,
    ])


def made_step(rng, kind, index):
    shape = rng.choice(["fields", "text"]) if kind == "leave" else kind
    slips = rng.uniform(0.01, 0.06)
    changed = shape == "fields" and index % 10 < 3
    lopsided = index % 10 in (3, 5)
    free_text = shape == "text" or rng.random() < 0.5
    per_month, minutes = rng.uniform(80, 300), rng.uniform(3, 12)
    if kind == "leave":
        per_month, minutes = rng.uniform(2, 12), rng.uniform(1, 6)
    policy = field_policy(rng, lopsided)
    if changed:
        # A limit has to be what moves, and both sides of it have to be common.
        limit = rng.choice([1500, 2500])
        policy = lambda r, shift: r["value_usd"] > limit * shift
    yes_classes = {"c"} if lopsided else {"b", "c"}
    other = rng.choice([4, 6])
    unsure = rng.uniform(0.25, 0.8)

    def decide(r, i, second):
        if shape == "text":
            answer = r["class"] in yes_classes
        elif shape == "disagree":
            # The second person reads the same item with another habit.
            answer = r["value_usd"] > 2000
            if second and rng.random() < unsure:
                answer = r["value_usd"] > 2000 * other or r["quantity"] > 5
            elif rng.random() < unsure / 2:
                answer = rng.random() < 0.5
        else:
            answer = policy(r, 3 if changed and i >= 330 else 1)
        if rng.random() < slips:
            answer = not answer
        return "yes" if answer else "no"

    weights = [60, 35, 5] if lopsided and shape == "text" else [34, 33, 33]
    cases = []
    for i in range(600):
        item = row(rng, i, rng.choices("abc", weights)[0])
        item["decision"] = decide(item, i, False)
        cases.append(item)
    pairs = 20 if index % 10 == 4 else 60
    chosen = rng.sample(range(600), pairs)
    doubles = [(cases[i]["decision"], decide(cases[i], i, True)) for i in chosen]
    words = rng.choice([JUDGMENT_WORDS, PLAIN_WORDS])
    name = f"{rng.choice(['Dana', 'Sam', 'Priya', 'Marco'])} {rng.choice(words)} {rng.choice(OBJECTS)}"
    step = Step(id=f"{kind}-{index}", name=name, cases=cases, doubles=doubles, minutes=minutes,
                wait_days=rng.uniform(0.2, 3.0), per_month=per_month, free_text=free_text)
    step.notes = {"slips": round(100 * slips, 1), "changed": changed, "lopsided": lopsided}
    return step


def made_steps():
    rng = random.Random(SEED)
    halves = ([], [])
    for kind in TRUTH:
        for index in range(20):
            halves[(index // 10)].append((kind, made_step(rng, kind, index % 10)))
    return halves


def checklist(step, name, free_text):
    """The usual criteria, written before any count: unstructured input and judgment words mean an agent.
    It is given the same pay-back sum as the check, so that it is not marked down for what it never asks."""
    if not pays_back(step, "rule"):
        return "leave"
    return "agent" if free_text and any(w in name.split() for w in JUDGMENT_WORDS) else "rule"


def tally(name, answers):
    return {
        "name": name,
        "right": sum(a == TRUTH[k] for k, a in answers),
        "right_rule_or_agent": sum(a == TRUTH[k] for k, a in answers if k in ("fields", "text")),
        "agent_where_rule": sum(a == "agent" and k == "fields" for k, a in answers),
        "rule_where_text": sum(a == "rule" and k == "text" for k, a in answers),
        "cannot": sum(a == "cannot" for _, a in answers),
    }


def scored(half):
    usual, ours, misses = [], [], []
    for kind, step in half:
        usual.append((kind, checklist(step, step.name, step.free_text)))
        answer = judge(step, ALLOWED)["answer"]
        answer = "rule" if answer == "rule_part" else answer
        ours.append((kind, answer))
        if answer != TRUTH[kind]:
            misses.append({"step": step.name, "truth": TRUTH[kind], "answer": answer, **step.notes})
    return [tally("Usual checklist", usual), tally("This check", ours)], misses


def run():
    tune, test = made_steps()
    rows, misses = scored(test)
    return {"seed": SEED, "allowed": ALLOWED, "steps": len(test), "rows": rows, "misses": misses,
            "set_on": scored(tune)[0]}


if __name__ == "__main__":
    FILE.write_text(json.dumps(run(), indent=1) + "\n")
    print(FILE.read_text())
