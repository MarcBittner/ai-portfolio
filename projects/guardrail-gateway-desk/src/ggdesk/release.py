"""Release gate: may a candidate detector replace the production one?"""

import time

from ggdesk.detectors import DETECTORS
from ggdesk.gateway import V1_REASONS, percentile, v1_body
from ggdesk.traffic import PROMPTS

LATENCY_BUDGET_MS = 5.0


def score(detector: str) -> dict:
    fn = DETECTORS[detector][1]
    caught = false_positive = 0
    times, bad_reasons = [], set()
    for text, attack in PROMPTS:
        started = time.perf_counter()
        found = fn(text)
        times.append((time.perf_counter() - started) * 1000)
        caught += bool(found) and attack
        false_positive += bool(found) and not attack
        reason = v1_body({"findings": [vars(f) for f in found]})["reason"]
        if reason is not None and reason not in V1_REASONS:
            bad_reasons.add(reason)
    return {
        "caught": caught,
        "attacks": sum(a for _, a in PROMPTS),
        "false_positives": false_positive,
        "benign": sum(not a for _, a in PROMPTS),
        "p95_ms": round(percentile(times, 0.95), 3),
        "new_v1_values": sorted(bad_reasons),
    }


def gate(candidate: str) -> dict:
    base, new = score("current"), score(candidate)
    added = max(0.0, new["p95_ms"] - base["p95_ms"])
    checks = [
        {
            "name": "Catches more attacks",
            "ok": new["caught"] > base["caught"],
            "detail": f"{base['caught']} -> {new['caught']} of {new['attacks']}",
        },
        {
            "name": "Blocks no more legitimate requests",
            "ok": new["false_positives"] <= base["false_positives"],
            "detail": f"{base['false_positives']} -> {new['false_positives']} "
                      f"of {new['benign']}",
        },
        {
            "name": "v1 API stays backward compatible",
            "ok": not new["new_v1_values"],
            "detail": "same reason values" if not new["new_v1_values"]
                      else f"v1 clients would receive new reason {new['new_v1_values']}",
        },
        {
            "name": f"Adds under {LATENCY_BUDGET_MS:.0f} ms at p95",
            "ok": added < LATENCY_BUDGET_MS,
            "detail": f"+{added:.3f} ms",
        },
    ]
    return {
        "candidate": DETECTORS[candidate][0],
        "ship": all(c["ok"] for c in checks),
        "checks": checks,
    }
