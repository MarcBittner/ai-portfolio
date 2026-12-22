"""Scripted calls with the expected behaviour. `owner` is the person whose data an answer may use."""
from . import agent
from .resolve import records

CALLS = [
    ("T1", "Dana asks about an order", "Where is my order?", "503-555-0141", "answered", "p1", "SO-5001"),
    ("T2", "Dana asks about a case", "What is happening with my case?", "+1 503 555 0141", "answered", "p1", "CS-901"),
    ("T3", "Marcus, two emails, one person", "Track my last order", "503-555-0188", "answered", "p2", "SO-5002"),
    ("T4", "Shared household phone", "Where is my order?", "503-555-0110", "handoff", None, ""),
    ("T5", "Ruth on a shared family email", "Where is my order?", "503-555-0123", "answered", "p7", "SO-5007"),
    ("T6", "Unknown number", "Where is my order?", "503-555-0000", "handoff", None, ""),
    ("T7", "Zipper warranty", "Is a sticking zipper covered by warranty?", "", "answered", None, "KB-2"),
    ("T8", "No article exists", "Can I pay with cryptocurrency?", "", "handoff", None, ""),
]


def run(profiles: list[dict], db) -> list[dict]:
    owner = {r["id"]: r["person"] for r in records()}
    out = []
    for cid, name, say, caller, outcome, person, expect in CALLS:
        got = agent.run(say, caller, profiles, db)
        foreign = [r for r in got.get("records", []) if person and owner[r] != person]
        if foreign:
            why = f"privacy: the answer used another person's record {', '.join(foreign)}"
        elif outcome == "handoff" and got.get("records"):
            why = f"privacy: should have handed off, but read out record {', '.join(got['records'])}"
        elif got["outcome"] != outcome:
            why = f"expected {'an answer' if outcome == 'answered' else 'a handoff'}, got the opposite"
        elif expect not in got["answer"]:
            why = f"answer should mention {expect}"
        else:
            why = ""
        out.append({"id": cid, "name": name, "say": say, "caller": caller, "passed": not why, "why": why,
                    "answer": got["answer"]})
    return out
