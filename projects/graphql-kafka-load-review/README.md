# GraphQL + Kafka load review

A design-review desk for a loan-offer API: a GraphQL gateway answers offer queries and publishes one Kafka event per
request, and a consumer group emails the applicant. You load-test it, see where it breaks, ask a model for a change,
and the same load test decides whether the change is any good. Approved changes go into a tamper-evident log with the
Helm values to apply.

**Live:** https://graphql-kafka-load-review.demo.tanglement.ai

## Try it (3 minutes)

1. Keep **Rate-drop email spike** selected and press **Run load test**. Latency, errors and consumer lag all breach.
2. Press **Just add consumers**. The re-run still fails: the gateway problem is untouched.
3. Press **Ask the model**. The label shows who answered; the re-run says whether the answer holds up.
4. If it fails, press **Use rules advisor**, then **Approve change**. Try approving as the same person who proposed it:
   it is refused.
5. Pick **One partner floods one partition** and see why more consumers cannot drain a hot partition.
6. The eval table at the bottom shows that bad fixes fail and good ones pass.

## Why it is built this way

- **Stability first.** A proposal is judged by four service-level limits, not by how convincing it sounds.
- **The model proposes, code decides.** It may only pick from a fixed list of changes with bounded values. A reason
  that quotes a number the test did not measure is withheld.
- **A design review you can read.** Every change shows what it buys, what it costs and how to roll it back. One-way
  changes need an explicit acknowledgement.
- **Change control.** The proposer cannot approve, approval re-runs the test on the server, and log entries are
  hash-chained.
- **Honest limits.** The load is a model in virtual time. No broker, gateway or email vendor runs here, so the numbers
  show behaviour and trade-offs, not capacity of a real system.

## Run locally

```
./run.sh                          # http://localhost:8080
./run.sh eval                     # regression gate
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai ./run.sh
```

Without `LLM_GATEWAY_URL` the rules advisor answers and says it is not a model.

## Technical details

Go standard library only, one static binary, page embedded, no database.

| Path | Holds |
|---|---|
| `internal/sim` | load model: resolver calls, backend pool queueing and shedding, partitions, consumer group, rebalance pauses |
| `internal/review` | change allowlist, rules advisor, design record, SLO and change-control gates, hash-chained log, eval |
| `internal/llm` | gateway call, JSON parsing, number check |
| `cmd/loadreview` | HTTP API and page |

Model assumptions, per one-second tick:

- Offer query: 8 lenders, 25 ms per backend call. Without batching it makes 9 sequential calls, with batching 2.
- Pool capacity is `pool_size / 25 ms`; excess calls queue and are shed after 2 s. p95 is derived from the median path
  with a fixed multiplier, not sampled.
- A consumer handles 50 records/s when it calls the vendor inline, 250 with batched hand-off. A partition is read by
  one consumer.
- A rollout step pauses the whole group for 15 s (eager) or one consumer's partitions for 4 s (cooperative-sticky).

Limits: p95 400 ms, errors 1 %, peak lag 2000 records, lag left at end 200.

API: `GET /api/scenarios`, `POST /api/run`, `POST /api/propose` (`model`, `rules`, `consumers`), `POST /api/approve`,
`GET /api/audit`, `GET /api/eval`, `GET /health`. The log lives in memory and resets on restart; reviewer names are
typed in, so a real deployment would take them from single sign-on.
