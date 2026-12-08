"""Synthetic labelled cases for three prototype ideas. Same generator, different vocabulary."""

from __future__ import annotations

import random

NOISE = ("please", "thanks", "again", "today", "team", "urgent", "hello", "quick", "still", "update", "also", "just")

DOMAINS: dict[str, dict] = {
    "support": {
        "title": "Support inbox triage",
        "idea": "Route inbound support email to the right queue before a person reads it.",
        "classes": {
            "billing": "invoice charge refund receipt payment card overcharged",
            "bug": "error crash broken fails timeout exception stuck",
            "howto": "how guide where configure setup steps tutorial",
            "cancel": "cancel terminate close downgrade unsubscribe leaving",
        },
    },
    "leads": {
        "title": "Inbound lead qualification",
        "idea": "Score inbound leads so the founders only call the ones that can buy this quarter.",
        "classes": {
            "hot": "budget approved demo pilot contract deadline purchase",
            "warm": "pricing compare options roadmap integration quote evaluating",
            "cold": "curious newsletter someday maybe browsing student",
            "spam": "winner crypto seo backlinks guarantee offshore",
        },
    },
    "invoices": {
        "title": "Invoice line categorisation",
        "idea": "Tag every line on a vendor invoice with a ledger category for the books.",
        "classes": {
            "software": "license subscription seats saas api hosting",
            "travel": "flight hotel taxi mileage train lodging",
            "meals": "lunch dinner coffee catering restaurant snacks",
            "equipment": "laptop monitor keyboard dock cable headset",
        },
    },
}


def vocab(domain: str) -> dict[str, list[str]]:
    return {c: w.split() for c, w in DOMAINS[domain]["classes"].items()}


def generate(domain: str, n: int, seed: int) -> list[dict]:
    rng = random.Random(f"{domain}:{seed}")
    voc = vocab(domain)
    labels = list(voc)
    out = []
    for i in range(n):
        label = labels[i % len(labels)]
        words = rng.sample(voc[label], 2 if rng.random() < 0.6 else 1)
        if rng.random() < 0.5:
            words.append(rng.choice(voc[rng.choice([c for c in labels if c != label])]))
        words += rng.sample(NOISE, 2)
        rng.shuffle(words)
        out.append({"id": f"{domain}-{seed}-{i}", "text": " ".join(words), "label": label})
    rng.shuffle(out)
    return out
