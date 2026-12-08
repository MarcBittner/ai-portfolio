# test-farm-orchestrator

A simulated farm that runs thousands of browser, iOS-simulator and Android-emulator tests in parallel. It answers three questions an infrastructure owner asks after every busy day: where do tests wait, what is the farm costing, and why do some tests fail on one machine but pass on another.

**Live:** https://test-farm-orchestrator.demo.tanglement.ai (synthetic farm, nothing real)

## Try it in three minutes

1. Open the page. One run of 3,600 sessions is already simulated across four worker pools: Chromium on Linux, iOS simulators on Mac hosts, Android emulators and GPU visual diffing. Two pools miss their wait target, and the GPU pool is 10% used but paid for around the clock.
2. Press **Analyze**. Five problems appear with the numbers behind them, and five changes are proposed.
3. Open the **Flaky tests** tab. Six tests fail about half the time on one browser image, and four Android tests fail when a worker packs five or more emulators. Two other tests fail often everywhere, and the page says that is a retry problem, not an infrastructure one.
4. Read a change: the diff, the simulated effect on wait, utilization and monthly cost, and the blast radius (how much of the fleet it touches).
5. Press **Apply** straight away. It is refused. Press **Approve**, then **Apply**. The audit log records both and the findings shrink.
6. Press **Try an oversized change**. It would restart every Chromium worker. The gate blocks it and says why.
7. Open **Run report** and write it. The numbers come from code. A model explains why the flakes cluster, names the capacity bottleneck and ranks the five changes. The page says which model answered, and shows a plain template instead if the model's text cites a number, pool, test, image or change that the code did not supply.
8. Open **Eval** to see the planner scored against the problems planted in the farm, with a floor on every row.

## Why it is built this way

- Code decides, the model narrates. Queue waits, cold starts, utilization, cost and blast radius come from a scheduler simulation that is tested to the digit. The model only writes prose, and its text is checked before it is shown.
- Cold starts and capacity look the same on a dashboard (long waits) and need opposite fixes. The detector re-runs the pool with instant boots: if the wait disappears it is a cold-start problem and the fix is warm workers; if not, the pool is short of workers.
- A flaky test is only an infrastructure problem when failures concentrate somewhere. The detector looks for a browser image or a slot density where several tests fail at least five times more often than elsewhere. Tests that fail everywhere are listed separately.
- Fixes are the smallest that work, and the page shows their price. Keeping Chromium warm costs more per month; the page says so rather than hiding it.
- A change is a proposal with a diff, a blast-radius check, an approval step and an audit entry. Apply is a simulation: it changes the model, then the page re-runs it.

## Run it

```
pip install -e ".[dev]"
pytest -q
python -m farm.evalrun          # offline eval, exits 1 below the floors
uvicorn farm.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the run report uses its deterministic template.

## Technical details

- Python 3.11, FastAPI, a single static page. State is per browser session, in memory, capped at 200 sessions.
- `sim.py`: first-in first-out queue per pool, event-driven. A worker boots (cold start) only when a session would otherwise wait and the pool is below its maximum. Warm workers are billed all month; booted workers are billed from boot to their last session plus 60 seconds. Spot capacity is priced at 35% of on-demand and is not available for the Mac hosts. Monthly figures assume 900 runs.
- Workload and test history come from integer hashing (`data.py:hash32`), so every number reproduces on any machine. There is no random generator.
- `flaky.py`: 26 tests, 60 runs each, replayed against the current image mix and slot density of each pool. A config change therefore replays to a different history; the page labels this as simulated.
- Detectors (`detect.py`): cold-start tax, queue bottleneck, idle always-on capacity (monthly utilization under 25%), flaky image cluster, flaky density cluster.
- Planner (`planner.py`): picks the smallest `warm_min` or `max_workers` that meets the wait target by re-simulating, always keeps one GPU worker warm, and rolls the bad image back to the best remaining one. The gate allows at most 2 pools and 30% of the fleet's workers in one change.
- Eval (`evalrun.py`): the answer key is the set of problems planted in the seed, so recall and precision measure the detectors only. The other rows are invariants on the planner's output: every pool meets its target, capacity changes are minimal (one worker fewer fails), nothing is left after applying, failed sessions in the replayed history fall by at least 60%, the gate and approval hold, and ungrounded model text is rejected.
- Grounding check (`report.py`): every number in the model's text must appear in the facts given to it, and any pool, test, image or change id must be one the code supplied.
- LLM: the shared gateway's `/v1/chat/completions`, with the visitor's address passed through. Tiers other than a hosted free model are labelled in the page. The gateway's offline tier is treated as no answer.
- Container: non-root, listens on `$PORT`, `GET /health`, 256 MB.
- Real use means replacing `data.py:seed_pools`, the workload and `flaky.history` with reads of the scheduler's queue metrics, billing export and test-result store.
