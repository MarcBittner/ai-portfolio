# game-event-cost-slo-desk

A cost desk for game telemetry pipelines on AWS and Snowflake. A day of game events, including a live-ops tournament that nearly triples traffic, is replayed through every candidate setting for the stream (Kinesis shards or on-demand), the S3 buffer (Firehose), Snowpipe and the scheduled Snowflake merge. A change is kept only if the cost per million events drops at least 5%, freshness p95 stays inside the pipeline's SLO, and no more events are dropped at the peak than its completeness SLO allows. A model can propose a setting and write the roadmap note; the replay decides, and code checks every number the model writes.

**Live:** https://game-event-cost-slo-desk.demo.tanglement.ai · all traffic is generated and fictional, prices are illustrative list prices, and approving simulates the change.

## Try this (about three minutes)

1. **Gameplay events.** `GAMEPLAY_EVENTS` is selected: 1.2 billion events a day, provisioned for the tournament peak all day, flushing small files every minute, merging every minute on a MEDIUM warehouse, and a third of the volume is client debug logs. Press **Replay and tune**. The answer is about 66% cheaper per million events: 40 shards, merges every 2 minutes on XSMALL, keep a quarter of the debug logs. Freshness p95 is 8.4 minutes against a 15-minute SLO.
2. Read **Why not one step cheaper?** 32 shards drop events during the tournament; merging every 5 minutes breaks freshness. That table is the reason the pick stops where it does. Press **Write roadmap note**: the model writes a short paragraph, and it is kept only if every number in it came from the replay.
3. **Ad revenue.** Pick `AD_REVENUE_EVENTS` and press **Ask the model first**. The model's proposal is shown and replayed. If it breaks the 10-minute SLO or samples revenue events, the page says why and shows the search's answer: leave on-demand for 12 provisioned shards and shrink a LARGE warehouse to XSMALL, about 85% cheaper.
4. **Store receipts.** Pick `STORE_RECEIPTS`. It is already at the smallest settings a 4-minute SLO and zero-loss rule allow, so the page says to leave it alone and shows what each cheaper notch would break.
5. **Bad proposals.** Size the stream for the daily average, flush every 15 minutes, sample revenue events, zero shards. Each is refused with the reason.
6. **Eval tab.** Three pipelines with expected outcomes and four bad proposals, offline and reproducible.

## Why it is built this way

- Cost per million events is the number a platform team can steer by, and it only means something next to the SLOs. Here freshness and completeness are hard constraints and cost is the objective, so a saving that drops tournament events or delays the live-ops dashboard is not a saving.
- The replay covers the whole day. Averages hide the live-ops peak, which is exactly where a stream sized for the mean drops events.
- The model proposes, the replay decides. A proposal is parsed, validated (known size, Firehose's 60-900 s buffer range, no sampling on revenue pipelines), replayed and compared with today. A wrong answer costs a rejected row.
- Every stage's cost is shown before and after, so a reviewer can see where the money goes (here, mostly the always-on merge warehouse) and disagree with the pick rather than trust it.
- The rollout is reversible: a Terraform change for the stream and buffer, SQL for the warehouse and task, a 24-hour watch through the next live-ops peak, and a revert to the recorded setting on breach.
- Honest labels: the page shows which model answered, or that none did, and why a model note was replaced.

## Run it locally

```bash
cd projects/game-event-cost-slo-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gamecost.api:app --port 8080
PYTHONPATH=src python -m gamecost.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on **Ask the model first** and model-written roadmap notes. Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Traffic** (`pipelines.py`): a 24-hour UTC curve for a global casual audience, multiplied by a live-ops boost from 18:00 to 21:00. Each pipeline has events per day, event size, debug share, whether debug sampling is allowed, a freshness SLO (p95 minutes from event to queryable) and a completeness SLO.
- **Replay** (`replay.py`), per hour: a provisioned shard takes 1,000 records/s and traffic bursts 1.3x the hourly mean, so anything above `shards * 1000 * 3600 / 1.3` is dropped after SDK retries; on-demand never drops and is billed per stream-hour and per GB. Firehose writes `3600 / buffer * 4` files an hour; Snowpipe bills per 1,000 files and per GB, so small files cost. The merge task runs every `interval` minutes for `15 s + rows / throughput(size)` and is billed with a 60-second minimum plus a 60-second auto-suspend tail, capped at the hour. Freshness is `buffer + 1 min Snowpipe + max(interval, runtime) + runtime`; p95 is weighted by delivered events. Totals use `math.fsum`.
- **Guard:** valid values, completeness, then freshness p95, then at least 5% cheaper than today.
- **Search** (`tuner.py`): 15 shard options x 5 buffers x 6 intervals x 5 sizes x up to 3 debug sampling rates. Among passing settings within 1% of the cheapest it takes the one with most freshness headroom; none passing means abstain. **Why not one step cheaper** moves each knob one notch from the pick and replays it.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the gateway's `offline` tier counts as no answer. Proposals must be one JSON object in 120 tokens. Roadmap notes (`narrate.py`) are kept only if every number in them appears in the replay facts; otherwise a template note is shown with the rejected draft.
- **Eval** (`evaluate.py`): 3 pipelines with expected outcomes and 4 bad proposals; gate: all pass. Traffic and prices are generated by this repo, so it gates the replay and the guard, not real-world savings.
- **Stand-in caveats:** a simplified cost and latency model. Kinesis enhanced fan-out, Lambda consumers, Snowpipe Streaming, warehouse queueing and multi-cluster scaling are not modelled.
- **API:** `GET /health`, `/api/pipelines`, `/api/prices`, `POST /api/tune`, `/api/decide` (409 on a second decision), `/api/note`, `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
