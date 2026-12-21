# multitenant-stream-platform

A small, runnable model of a shared stream-processing platform for several teams. It shows the parts that make such a platform hard to operate, in four tabs, with synthetic data.

**Live:** https://multitenant-stream-platform.demo.tanglement.ai (synthetic data only)

## Try this (about 3 minutes)

1. **Recovery.** Press Run. A job over three tenants' events is killed at event 230, restored from the last checkpoint at 200 and replayed. The results match a run with no crash, and the page shows how many windows were re-emitted and collapsed. Set "Checkpoint every" to 200: more events are replayed, the answer is the same.
2. **Tenants and SLOs.** Press Run with quotas on: the bursting tenant pages and the other two stay quiet. Untick "Per-tenant quotas": one shared queue lets the burst delay everyone, and all three page. The incident timeline says when each tenant first missed the target.
3. **Terraform review.** Press Plan on the sample manifest. It is blocked: one tenant checkpoints every 900 s against a 300 s recovery target and has no alarm. Fix both and plan again; it is allowed.
4. **Flink or not.** Tick "state across events" and "event time" and "exactly once": use Flink. Tick only "simple transform" and "hourly is fine": do not.

## Why it is built this way

- **Tested rules decide.** Windows, watermarks, checkpoints, burn rates and plan findings come from plain code with tests. No model is involved.
- **Recovery is proved, not claimed.** Every crash run is compared with a clean run over the same events; the demo says NO if they ever differ.
- **Isolation is measured.** The same load runs with and without quotas, so the effect of the quota is a number, not an argument.
- **Honest limits.** One process, one partition per run, a tick-based capacity model, and a regex reader for the manifest. It is not Flink, Terraform or a real cluster.

## Run locally

```bash
./run.sh setup
./run.sh serve   # http://127.0.0.1:8040
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, one static page; no database. Container listens on `$PORT`, `GET /health`, 128 MB.
- `engine.py`: keyed tumbling windows (10 s), watermark = newest event time minus 5 s, late events dropped and counted, deep-copied checkpoints of state plus source offset, restore and replay, idempotent sink keyed by tenant, key and window. `capacity_sim` runs 60 ticks at 150 events per tick with either FIFO or per-tenant quotas with work-conserving spare capacity; SLO is 99% within 3 ticks and burn rate is the bad fraction over the 1% budget, paging at 2 or more.
- `iac.py`: reads `tenant "x" { ... }` blocks and reports slot oversubscription, missing or slow checkpoints, heap state, and missing alarms.
- `fit.py`: seven workload traits to a verdict with reasons for and against.
