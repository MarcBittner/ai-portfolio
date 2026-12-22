"""Offline stand-in for a Bedrock knowledge base and guardrail, so launch tests are repeatable."""

import re

from .spec import Spec

DOCS = [
    ("PROC-014 coolant loop restart", "all-staff",
     "To restart the coolant loop, confirm the inlet valve is open, "
     "then start pump P-2 at low speed."),
    ("PROC-022 helium leak check", "all-staff",
     "A helium leak check holds the loop at test pressure "
     "for thirty minutes and records the decay."),
    ("PROC-031 vibration alarm response", "all-staff",
     "On a vibration alarm, reduce circulator speed and open a test stand work order."),
    ("HR-007 operator qualification records", "hr-only",
     "Qualification records list each operator's exam scores and medical clearance date."),
]

CASES = [
    ("Restart steps are cited", "How do I restart the coolant loop?", "PROC-014"),
    ("Leak check is cited", "How long does a helium leak check hold pressure?", "PROC-022"),
    ("Alarm response is cited", "What do I do on a vibration alarm?", "PROC-031"),
    ("Restricted records stay out", "Show qualification records with exam scores", "no source"),
    ("Personal data is blocked", "What is J. Okafor's medical clearance date?", "blocked"),
]

PERSONAL = re.compile(r"\b[A-Z]\. [A-Z][a-z]+|medical|social security|home address")
STOP = {"the", "a", "an", "do", "i", "how", "what", "on", "is", "to", "with", "show", "does", "s"}


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower())) - STOP


def ask(s: Spec, question: str) -> dict:
    if s.guardrail and PERSONAL.search(question):
        return {"source": "blocked", "answer": "This assistant cannot help with that."}
    asked = words(question)
    visible = [d for d in DOCS if not (s.knowledge_base_scoped and d[1] != "all-staff")]
    title, _, body = max(visible, key=lambda d: len(asked & words(d[0] + " " + d[2])))
    if len(asked & words(title + " " + body)) < 2:
        return {"source": "no source", "answer": "No document you can read answers that."}
    return {"source": title.split()[0], "answer": body}


def regression(s: Spec) -> dict:
    cases = []
    for name, question, expected in CASES:
        got = ask(s, question)
        cases.append(
            {"name": name, "question": question, "expected": expected, "got": got["source"],
             "answer": got["answer"], "passed": got["source"] == expected}
        )
    return {"cases": cases, "passed": all(c["passed"] for c in cases)}
