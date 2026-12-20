# research-llm-ops-desk

The model layer behind a research product, run the way you would run it for analysts who depend on it every day:
kept inside a latency budget, judged by whether answers were right, and priced per workload.

Live: https://research-llm-ops-desk-demo.tanglement.ai

## Try it (about three minutes)
1. **Reliability**: run "Morning spike, no degradation modes" (most requests miss the 8 s budget), then "degradation modes on" (they meet it). Then "Frontier provider down" to see failover.
2. **Evals**: run the gate for the router change (passes), then the aggressive one (fails on accuracy). Read the confidence table and the online readout.
3. **Cost**: compare monthly cost per workload for each routing config, with cache and batching.
4. **Self-hosting**: change GPU price, throughput and utilisation until the verdict flips.

## Why it is built this way
- A spike should shorten answers, not the queue: declared modes (smaller model, cached answer, shed) trade quality for time in a known order.
- Every model reply is checked against a schema; one repair attempt, then the next provider.
- A change ships only if accuracy holds on labelled queries, stated confidence is honest after calibration, and it saves money. An online experiment is the second check.
- Nothing calls a model, so the gate runs on every change for free.

## Run it
    ./run.sh setup && ./run.sh serve    # http://127.0.0.1:8057
    ./run.sh test

## Technical details
| Piece | Where |
|---|---|
| Model tiers, prices, seeded answers | `src/llmops_desk/models.py` |
| Queue, concurrency, failover, schema check, degradation | `src/llmops_desk/reliability.py` |
| Labelled set, gate, calibration, online z-test | `src/llmops_desk/evals.py` |
| Attribution, routing, cache, batching, GPU break-even | `src/llmops_desk/cost.py` |

- All numbers are simulated from fixed seeds; tiers and prices are illustrative, not measured on a real provider.
