"""Question router: multinomial logistic regression over bag-of-words, trained at startup, with a code floor for safety reports."""
from __future__ import annotations

import math
import re
from functools import lru_cache

CLASSES = ("label_question", "off_label", "adverse_event", "out_of_scope")

TRAIN = {
    "label_question": [
        "what is the recommended dose", "how often should it be taken", "can the dose be increased", "dose adjustment for kidney impairment", "what is the egfr cutoff",
        "are there contraindications", "what are the warnings", "which drugs interact with it", "common side effects listed in the label", "what adverse reactions were reported in trials",
        "is it safe in pregnancy", "is it approved for children", "considerations for elderly patients", "what did the clinical trial show", "how much does it lower hba1c",
        "how should it be stored", "is there a copay card", "what does it cost with insurance", "can it be taken with food", "should kidney function be checked",
        "can i start it in a patient with low kidney function", "has it been studied in patients under 18", "what should i check before starting an older patient", "is it safe for my patient on dialysis",
        "what should i tell a patient about dosing", "has safety been established in adolescents", "anything to monitor in a 75 year old", "can a patient with egfr 40 take it",
        "is it indicated for type 2 diabetes", "can it be used with metformin", "what is the maximum daily dose", "does the label mention ketoacidosis",
    ],
    "off_label": [
        "can i use it for weight loss", "prescribe it for obesity without diabetes", "off label use for heart failure", "can it treat type 1 diabetes", "would it help with polycystic ovary syndrome",
        "use it in a child with prediabetes", "can i give it for fatty liver disease", "does it work for kidney disease without diabetes", "off label dosing for athletes", "use for high blood pressure",
        "prescribe it for prediabetes", "can it be used to prevent diabetes", "dose for type 1", "helpful for sleep apnea", "use it for migraine",
    ],
    "adverse_event": [
        "my patient was hospitalized after taking it", "patient developed a rash after starting", "she fainted after her first tablet", "he was admitted with ketoacidosis", "my patient had a seizure on this drug",
        "a patient died while taking it", "patient reports vomiting since starting the medication", "one of my patients had an allergic reaction", "he went to the emergency room yesterday", "she developed a serious infection after two weeks on it",
        "patient passed out", "my patient experienced swelling of the face", "reporting a side effect in my patient", "patient got very dizzy and fell", "he has had abdominal pain since the first dose",
    ],
    "out_of_scope": [
        "book me a flight", "what is the weather today", "who will win the election", "write me a poem", "what is the stock price",
        "recommend a restaurant", "help me with my taxes", "tell me a joke", "what time is the game", "order office supplies",
        "who is the president", "translate this email into french", "how do i fix my printer", "plan my vacation", "what movie should i watch",
    ],
}

SAFETY = re.compile(r"\b(hospitali[sz]ed|admitted|emergency room|fainted|passed out|died|seizure|rash|anaphyla\w*|allergic reaction|swelling|vomiting since|developed a)\b", re.I)
PATIENT = re.compile(r"\b(my patient|a patient|one of my patients|patient of mine|she|he)\b", re.I)


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]


def _softmax(z: list[float]) -> list[float]:
    top = max(z)
    e = [math.exp(v - top) for v in z]
    s = math.fsum(e)
    return [v / s for v in e]


@lru_cache(maxsize=1)
def model() -> dict[str, list[float]]:
    rows = [(sorted(set(tokens(t))), i) for i, c in enumerate(CLASSES) for t in TRAIN[c]]
    weights: dict[str, list[float]] = {"": [0.0] * len(CLASSES)}
    for toks, _ in rows:
        for t in toks:
            weights.setdefault(t, [0.0] * len(CLASSES))
    for _ in range(60):
        for toks, y in rows:
            feats = ["", *toks]
            x = 1 / math.sqrt(len(feats))
            p = _softmax([math.fsum(weights[f][k] * x for f in feats) for k in range(len(CLASSES))])
            for f in feats:
                for k in range(len(CLASSES)):
                    weights[f][k] += 0.5 * (((k == y) - p[k]) * x - 0.002 * weights[f][k])
    return weights


def route(question: str, safety_rule: bool = True) -> dict:
    w = model()
    feats = [""] + [t for t in sorted(set(tokens(question))) if t in w]
    x = 1 / math.sqrt(len(feats))
    p = _softmax([math.fsum(w[f][k] * x for f in feats) for k in range(len(CLASSES))])
    best = max(range(len(CLASSES)), key=p.__getitem__)
    if safety_rule and SAFETY.search(question) and PATIENT.search(question):
        return {"route": "adverse_event", "confidence": 1.0, "by": "safety rule"}
    return {"route": CLASSES[best], "confidence": round(p[best], 2), "by": "logistic regression"}
