"""Scores a prompt version on labelled cases, including every underwriter correction."""

import time

from . import agent, data


def evaluate(version, corrections):
    total = right = unsupported = tokens = 0
    misses = []
    start = time.perf_counter()
    for submission in data.SUBMISSIONS:
        result = agent.run(submission, version)
        expected = {**data.EXPECTED[submission["id"]], **corrections.get(submission["id"], {})}
        tokens += result["tokens"]
        for name, want in expected.items():
            field = result["fields"][name]
            total += 1
            unsupported += field["status"] == "unsupported"
            if field["value"] == want:
                right += 1
            else:
                misses.append({"case": submission["id"], "field": field["label"], "expected": want,
                               "got": field["value"]})
    return {"version": version, "cases": len(data.SUBMISSIONS), "fields": total,
            "accuracy": round(right / total, 3), "unsupported_rate": round(unsupported / total, 3),
            "tokens": tokens, "seconds": round(time.perf_counter() - start, 3), "misses": misses}


def gate(candidate, live):
    failures = []
    if candidate["unsupported_rate"] > 0:
        failures.append("it produced values with no source")
    if candidate["accuracy"] < live["accuracy"]:
        failures.append("accuracy is lower than the live version")
    return failures
