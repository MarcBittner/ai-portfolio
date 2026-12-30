"""Invented records of one invented person, and the questions asked about them."""
import random
import re

SOURCES = ("calendar", "message", "receipt", "note")
# topic: the word used in the records, then wordings people ask with: old, recent, later
TOPICS = {
    "dental": ("teeth", "dentist", "molar"),
    "vehicle": ("car", "sedan", "wheels"),
    "lease": ("rent", "apartment", "landlord"),
    "flight": ("plane", "trip", "boarding"),
    "fitness": ("gym", "workout", "trainer"),
    "tuition": ("school", "class", "semester"),
    "veterinary": ("vet", "dog", "puppy"),
    "plumbing": ("sink", "leak", "pipe"),
    "laptop": ("computer", "notebook", "macbook"),
    "insurance": ("policy", "coverage", "premium"),
    "eyewear": ("glasses", "lenses", "optician"),
    "daycare": ("sitter", "nursery", "childcare"),
}
RECORDS = {
    "calendar": ["{t} appointment booked for {day} at {hour}", "{t} visit on the calendar {day} {hour}"],
    "message": ["message about {t} : they said to bring the form on {day}", "text thread on {t} : reply says running late {day}"],
    "receipt": ["receipt for {t} paid {amount} dollars by card", "invoice {t} total {amount} dollars settled"],
    "note": ["my note on {t} : ask about the {day} options", "saved note {t} : remember to compare prices"],
}
TRAIN_ASKS = {
    "calendar": ["when is my {w} thing", "what time is the {w} booking", "which day do i have the {w} one"],
    "message": ["what did they say about the {w}", "who texted me about {w}", "did anyone reply on the {w}"],
    "receipt": ["how much did i pay for the {w}", "what did the {w} cost me", "did i get charged for {w}"],
    "note": ["what did i write down about {w}", "what was my reminder on the {w}", "what did i want to ask about {w}"],
}
TEST_ASKS = {
    "calendar": ["when do i go in for the {w}", "what time should i leave for {w}"],
    "message": ["what did they say to me about {w}", "did anyone send a reply on {w}"],
    "receipt": ["how much did the {w} come to", "what did i pay on {w}"],
    "note": ["what did i write about the {w}", "remind me what i wanted to ask on {w}"],
}
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday")
STOP = {"a", "an", "the", "is", "my", "i", "do", "for", "on", "of", "to", "at", "by", "me", "in", "was", "did", "should", "have", "one", "thing", "they", "it"}


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]


def records() -> list[dict]:
    rng = random.Random(7)
    out = []
    for topic in TOPICS:
        for source in SOURCES:
            text = rng.choice(RECORDS[source]).format(t=topic, day=rng.choice(DAYS), hour=f"{rng.randint(8, 17)}:00", amount=rng.randint(30, 900))
            out.append({"id": len(out), "topic": topic, "source": source, "text": text, "words": words(text)})
    return out


DOCS = records()
BY_KEY = {(d["topic"], d["source"]): d["id"] for d in DOCS}


def question(text: str, topic: str, source: str) -> dict:
    return {"q": text, "words": words(text), "topic": topic, "source": source, "answer": BY_KEY[topic, source]}


def ask_set(templates: dict, tiers: tuple, seed: int, n: int | None = None) -> list[dict]:
    rng = random.Random(seed)
    rows = [question(t.format(w=TOPICS[topic][tier]), topic, source)
            for topic in TOPICS for source, ts in templates.items() for t in ts for tier in tiers]
    rng.shuffle(rows)
    return rows if n is None else rows[:n]


def launch_rows() -> list[dict]:
    return ask_set(TRAIN_ASKS, (0,), 11)


HOLDOUT = ask_set(TEST_ASKS, (0, 1), 23)
LATER_HOLDOUT = ask_set(TEST_ASKS, (2,), 29)

BATCHES = {
    "feedback_week": "This week's confirmed answers, including newer wordings",
    "message_clicks": "Click logs where people mostly tapped messages",
    "bad_labels": "A labelling export where most answers are wrong",
    "test_leak": "An export that copied the test questions",
    "tiny": "Only a dozen examples",
    "later_wording": "Confirmed answers to the latest wordings",
}


def batch(name: str) -> list[dict]:
    rng = random.Random(f"batch-{name}")
    if name == "feedback_week":
        return ask_set(TRAIN_ASKS, (0, 1), 31, 220)
    if name == "later_wording":
        return ask_set(TRAIN_ASKS, (0, 1, 2), 37, 330)
    if name == "message_clicks":
        rows = ask_set(TRAIN_ASKS, (0, 1), 41, 220)
        return [r | {"answer": BY_KEY[r["topic"], "message"]} if rng.random() < 0.8 else r for r in rows]
    if name == "bad_labels":
        rows = ask_set(TRAIN_ASKS, (0, 1), 43, 220)
        return [r | {"answer": rng.randrange(len(DOCS))} if rng.random() < 0.85 else r for r in rows]
    if name == "test_leak":
        return ask_set(TRAIN_ASKS, (0, 1), 47, 150) + HOLDOUT[:40]
    if name == "tiny":
        return ask_set(TRAIN_ASKS, (0, 1), 53, 12)
    raise KeyError(name)
