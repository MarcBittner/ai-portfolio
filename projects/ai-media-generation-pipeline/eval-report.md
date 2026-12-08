# Eval report

Offline, deterministic. Regenerate: `./run.sh eval`.

## Planner (rule planner; hand-labelled scenes)

- labelled shots: 21
- shot size accuracy: 85.7% (gate >= 80%)
- camera move accuracy: 100.0% (gate >= 80%)
- shot count match: 100.0%
- guard recall on refusal cases: 100% (gate 100%)
- guard false positives on near-miss cases: 0% (gate 0%)

## Pipeline reliability (24 plans per scenario, injected faults)

| scenario | jobs | succeeded | failed | degraded | retries | spent (c) | billing delta | double charged |
|---|---|---|---|---|---|---|---|---|
| baseline (provider faults 0-40%) | 63 | 63 | 0 | 11 | 18 | 560 | 0 | 0 |
| video provider down | 63 | 63 | 0 | 27 | 8 | 252 | 0 | 0 |
| all providers down | 63 | 0 | 63 | 0 | 6 | 0 | 0 | 0 |

Every job reached a terminal state in every scenario: True.
Regression gate: PASS
