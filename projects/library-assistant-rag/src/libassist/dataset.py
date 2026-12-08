"""Staff view: preprocess and analyse a synthetic patron question log."""

import random
import re
from collections import Counter

from libassist import engine

SEED = 7
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
CARD = re.compile(r"\b\d{10,14}\b")
PHONE = re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b")
SPANISH = re.compile(r"[¿¡ñáéíóú]|\b(cuánto|cuesta|tarjeta|biblioteca|libro|horario)\b", re.I)

QUESTIONS = [
    "How long can I keep a book before it is due?",
    "How many times can I renew a paperback?",
    "What is the daily late fee on an overdue book?",
    "How many holds can I place at once?",
    "What do I need to bring to get a library card?",
    "How fast do you send scanned journal articles?",
    "How far ahead can I book a study room?",
    "When is the main branch open on Sunday?",
    "How many streaming movies can I watch each month?",
    "What does printing from my phone cost in color?",
    "How do I get my card PIN reset?",
    "Is the book drop open on 25 December?",
]
GAPS = [
    "Do you have a 3D printer I can use?", "Can I bring my dog into the library?",
    "Is there parking behind the main branch?", "Do you lend out telescopes or tools?",
    "Can I rent a locker for the day?",
]
SPANISH_Q = ["¿Cuánto cuesta una tarjeta de la biblioteca?", "¿Cuál es el horario del domingo?"]
NOISE = (
    lambda q, r: q.upper(), lambda q, r: f"  {q}  ", lambda q, r: q.lower().rstrip("?"),
    lambda q, r: f"{q} my email is reader{r.randint(1, 40)}@example.org",
    lambda q, r: f"{q} card {r.randint(10**11, 10**12 - 1)}",
    lambda q, r: f"{q} call {r.randint(200, 999)}-555-{r.randint(1000, 9999)}",
    lambda q, r: q, lambda q, r: q, lambda q, r: q, lambda q, r: q, lambda q, r: q,
)


def generate(n: int = 400) -> list[str]:
    rnd = random.Random(SEED)
    out = []
    for _ in range(n):
        roll = rnd.random()
        base = (rnd.choice(QUESTIONS) if roll < 0.72 else rnd.choice(GAPS) if roll < 0.9
                else rnd.choice(SPANISH_Q) if roll < 0.96 else rnd.choice(["", "??", "hi"]))
        out.append(rnd.choice(NOISE)(base, rnd))
    return out


def scrub(line: str) -> tuple[str, int]:
    hits = 0
    for rx, tag in ((EMAIL, "[email]"), (CARD, "[card]"), (PHONE, "[phone]")):
        line, k = rx.subn(tag, line)
        hits += k
    return line, hits


def preprocess(raw: list[str]) -> dict:
    cleaned, pii, short, spanish = [], 0, 0, 0
    for line in raw:
        text, k = scrub(line)
        pii += k
        text = re.sub(r"\s+", " ", text).strip()
        text = re.sub(r"\[(email|card|phone)\]", "", text)
        if k:
            text = re.sub(r"\s*\b(my email is|card|call)\s*$", "", text.strip(), flags=re.I)
        text = text.strip(" ,.")
        if len(text) < 8:
            short += 1
            continue
        if SPANISH.search(text):
            spanish += 1
            continue
        if text.isupper():
            text = text.capitalize()
        text = text[0].upper() + text[1:].rstrip("?") + "?"
        cleaned.append(text)
    freq = Counter(t.lower() for t in cleaned)
    return {"raw": len(raw), "pii_redacted": pii, "dropped_short": short,
            "set_aside_non_english": spanish, "kept": len(cleaned),
            "unique": len(freq), "freq": freq}


def analyse() -> dict:
    raw = generate()
    pre = preprocess(raw)
    cats, gaps = Counter(), Counter()
    for q, n in pre["freq"].items():
        d = engine.decide(q)
        if d["disposition"] == "answer":
            cats[d["hits"][0]["category"]] += n
        else:
            gaps[q] += n
    answered = sum(cats.values())
    top_gaps = [{"question": q, "count": n} for q, n in gaps.most_common(5)]
    return {
        "seed": SEED,
        "steps": {k: v for k, v in pre.items() if k != "freq"},
        "answered": answered, "needs_staff": sum(gaps.values()),
        "answered_share": round(answered / max(1, answered + sum(gaps.values())), 3),
        "by_category": [{"category": c, "count": n} for c, n in cats.most_common()],
        "kb_gaps": top_gaps,
        "sample": [{"before": raw[i], "after": scrub(raw[i])[0]} for i in
                   [j for j, r in enumerate(raw) if scrub(r)[1]][:4]],
    }
