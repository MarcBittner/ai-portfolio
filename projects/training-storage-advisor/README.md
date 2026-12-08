# training-storage-advisor

A storage advisor for AI training clusters. It reads how datasets and checkpoints are used, finds what is wasting GPU time or money, and proposes the change with the exact numbers, a diff, and a safety check. Nothing is applied until a person approves it, and every step is logged.

**Live:** https://training-storage-advisor.demo.tanglement.ai · Synthetic cluster, fictional names and prices.

![The advisor on the seeded cluster](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Analyze the cluster**. Five problems appear, ordered by dollars: a dataset on slow object storage starving 512 GPUs, 48 KB files hitting the flash tier's metadata ceiling, every checkpoint of a long run kept, 210-day-idle data on flash, and the flash tier filling up faster than new capacity can arrive.
2. Press **2. Open the big change**. Moving the starved dataset to flash is **blocked**: 64 TB is over the 50 TB per-change limit and would leave the flash tier 91% full. Approve is refused; the attempt is in the audit log.
3. Press **3. Fix it in safe steps**. A 32 TB first wave passes. Approve it, then Apply (simulated). Findings are recomputed. The second wave is still blocked on headroom until you open the idle-data demotion and apply that first; applying it also shrinks the capacity order the advisor proposes (130 TB down to 80 TB), because 48 TB of flash is freed.
4. Press **4. Checkpoint retention simulator**, then **Use recommended**: 96 checkpoints (80.64 TB) become 18 (15.12 TB), with a gap of at most 6 hours between kept checkpoints. Change the numbers to see cost, rollback and the time each save blocks the job.
5. Press **5. Show the eval**: per-class precision and recall over generated clusters with injected faults and near-miss negatives.
6. Use **Your own dataset** to type a size, tier, file size and read rate and get the same analysis.

The explanation text can come from a free hosted model. The page says which model answered, and shows "offline rules" when none did or when its answer used a number the code did not compute.

## Why it is built this way

- **The code decides, the model explains.** Throughput, stall, cost, forecast and retention come from small tested functions. A model reply is kept only if every figure in it appears in the computed facts.
- **Changes are proposals.** Each has a diff, a before and after, and a blast-radius check (change size, destination headroom, active readers). Approve then apply, both audited.
- **Findings are recomputed from the applied changes**, so an earlier change can unblock or remove a later one.
- **Works offline.** No key is needed; the free model is an optional switch.

## Run locally

```bash
cd projects/training-storage-advisor
./run.sh setup
./run.sh demo      # the five findings in the terminal
./run.sh serve     # http://127.0.0.1:8021
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step; no database. Cluster state is rebuilt from the seed plus the list of applied change ids the page sends, so the server holds only approvals and an audit log per session (300 sessions kept). Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `sim.py`: placement across tiers; a dataset's read demand is split by placement, each part is capped by tier metadata operations per second times average file size, then tier bandwidth is shared proportionally. Stall is the shortfall; idle GPU cost is GPUs x 24 x hourly price x stall. Capacity forecast is a least-squares slope over 30 days of usage, giving days to 95% full. Retention policy: keep the last N, every K-th and the final checkpoint; the simulator returns kept count, TB, monthly cost, worst gap and the save time against tier write speed.
- `advise.py`: five detectors (bandwidth-starved dataset on a non-flash tier, metadata-limited small files, idle data on flash with no reader, retention that keeps at least 1.5x the recommended amount and saves at least $100/month, days to full below the 42-day procurement lead time). `blast()` checks size against the per-change limit, destination utilisation against 90%, and active readers; a blocked promotion offers a first wave. `converge()` applies every passing proposal until none remain.
- `explain.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), visitor id forwarded; tiers `fallback` and `offline` are labelled. Number validator: every figure of two or more digits in the reply must occur in the computed facts.
- `evaluate.py`: the seeded cluster against its answer key plus 60 generated clusters (injected faults at 40% per class, near-miss negatives such as 8% stall, 60-day idle data, 3% metadata overshoot, 60-day forecast). Gate: precision and recall at least 0.95 per class, and applying all proposals leaves no findings in at least 90% of clusters. The generator was written alongside the detectors, so this is a regression guard, not a benchmark.
- Limits: a tier is one aggregate bandwidth and metadata figure, not a model of Ceph placement groups, VAST protocol servers or the network; the forecast is linear; migration time is size over a fixed copy rate. Real use would feed these from measured telemetry.
