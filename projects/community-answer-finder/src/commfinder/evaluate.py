"""Labelled questions, scored per class for each retriever. `python -m commfinder.evaluate`."""

import math
import sys

from .forum import seed, titles
from .search import Index, supported

# (class, question, expected thread or None when the community has no answer)
CASES = [
    ("exact term", "X-Ferncast-Signature check fails", "t02"),
    ("exact term", "429 Too Many Requests", "t03"),
    ("exact term", "SAML SSO with Okta", "t09"),
    ("exact term", "GDPR request", "t10"),
    ("exact term", "Zapier trigger", "t06"),
    ("paraphrase", "why am I getting every notification repeated", "t01"),
    ("paraphrase", "someone wants us to forget everything we hold on them", "t10"),
    ("paraphrase", "reports are really laggy", "t08"),
    ("paraphrase", "we are being throttled while loading old history", "t03"),
    ("paraphrase", "were callbacks lost during our outage", "t16"),
    ("paraphrase", "getting raw data into bigquery", "t07"),
    ("not covered", "do you have an Android home screen widget", None),
    ("not covered", "can I pay by invoice in euros", None),
    ("not covered", "is there a dark theme", None),
]
MODES = ("keyword", "semantic", "hybrid")
GATE = {"exact term": 0.8, "paraphrase": 0.8, "not covered": 1.0}


def run() -> dict:
    index = Index(seed(), titles())
    table = []
    for cls, gate in GATE.items():
        cases = [c for c in CASES if c[0] == cls]
        row = {"class": cls, "n": len(cases), "gate": gate}
        for mode in MODES:
            scores = []
            for _, q, want in cases:
                hits = index.search(q, mode)
                if want is None:
                    scores.append(float(not hits or not supported(hits[0])))
                else:
                    rank = next((i for i, h in enumerate(hits, 1) if h["thread"] == want), 0)
                    scores.append(1 / rank if rank else 0.0)
            row[mode] = round(math.fsum(scores) / len(scores), 2)
        row["pass"] = row["hybrid"] >= row["gate"]
        table.append(row)
    return {"metric": "mean reciprocal rank; for 'not covered', share correctly declined",
            "table": table, "pass": all(r["pass"] for r in table)}


if __name__ == "__main__":
    report = run()
    for r in report["table"]:
        print(r)
    print("PASS" if report["pass"] else "FAIL")
    sys.exit(0 if report["pass"] else 1)
