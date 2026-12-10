"""Labelled cases for the review gate and the narrative check."""
from tidd import council

REVIEWS = {"route-small": "approved", "cpu-doc": "rejected", "one-llm": "rejected", "face-serverless": "approved-with-conditions"}

NARRATIVES = [
    ("route-small", "The distilled model keeps every tenant within targets and lowers the monthly bill. The route flag gives a fast way back.", True),
    ("route-small", "This change will save $48,213 a month and cuts latency by 90 percent for every tenant.", False),
    ("cpu-doc", "The change breaks accuracy targets and has no rollback path, so it should not go ahead as written.", True),
    ("cpu-doc", "This proposal is approved because CPU nodes are cheaper and the risk is low for every tenant.", False),
    ("one-llm", "The large model is not offered in the region where the bank's data must stay, so the change is turned down.", True),
]


def evaluate() -> dict:
    reviews = []
    for pid, want in REVIEWS.items():
        got = council.review(pid)["recommendation"]
        reviews.append({"case": council.BY_ID[pid]["title"], "expected": want, "got": got, "pass": got == want})
    narratives = []
    for pid, text, want in NARRATIVES:
        ok, why = council.check_narrative(text, council.review(pid))
        narratives.append({"case": text, "expected": "keep" if want else "reject", "got": "keep" if ok else "reject", "why": why, "pass": ok == want})
    return {"reviews": reviews, "narratives": narratives,
            "review_pass": sum(c["pass"] for c in reviews), "narrative_pass": sum(c["pass"] for c in narratives),
            "gate": all(c["pass"] for c in reviews + narratives)}
