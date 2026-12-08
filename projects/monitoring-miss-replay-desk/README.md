# monitoring-miss-replay-desk

Most outages that hurt are not the ones the alarms catch. This tool takes a production incident on a typical cloud API stack (gateway, containers on Fargate, an Aurora Postgres database, Lambda workers), replays it against the alarms that were in place, and shows which signals moved first with nobody watching them. A model then proposes the alarm that would have caught it, and code replays that alarm against the incident and against a quiet day before it is accepted. Accepted alarms come out as Terraform.

**Live:** https://monitoring-miss-replay-desk.demo.tanglement.ai · All metrics are generated; no real system is involved.

## Try this (about 3 minutes)

1. Pick the first incident (post-migration connection exhaustion). Press **1. Replay existing alarms**. Customers were affected from minute 100; none of the three alarms fired; a customer ticket at minute 131 was the first detection, 31 minutes late. Each small chart shows a signal with its alarm threshold (red dashed) and the impact start (grey dashed).
2. Press **2. Find the blind spots**. Database connections began climbing at minute 60, 40 minutes before customers noticed, and no alarm watched them. Gateway errors stayed under their threshold because retries hid the failures.
3. Press **3. Ask the model to propose one**. The model answers with one line: which metric, a multiplier on its quiet-day maximum, and how many minutes. Code turns that into a threshold. The page shows what it said, whether the replay accepted it (fires before impact, no false alarm on a quiet day) and which answered. If the small model's line is unusable or fails the replay, the code-derived alarm is used and the page says so. Then try your own: set a threshold of 100 for 1 minute and see it rejected for a false alarm on the quiet day.
4. Press **4. Write it** for the postmortem paragraph. Code writes every fact and number; the model adds one closing sentence about what to change, kept only if it contains no digits.
5. Press **5. Run the eval**: 10 generated incidents per class (connection exhaustion, replica lag with a too-loose alarm, restart loop, Lambda throttling) plus quiet days that must produce nothing.

Switch the incident at the top to see a different kind of miss: an alarm that exists but is set above anything the replica ever reached, a restart loop hidden by retries, a throttled Lambda.

## Why it is built this way

- **The code decides, the model proposes.** The model only suggests an alarm; whether it is accepted is a replay against the incident and a quiet day, so a plausible but noisy or late alarm is rejected.
- **A miss has a type.** An alarm can be absent (blind), present but too loose to fire (loose), or fine (covered). The fix differs for each.
- **Quiet-day false alarms count.** An alarm that would have caught the incident but fires on every ordinary Tuesday is not a fix.
- **Terraform out.** The accepted alarm is a CloudWatch alarm resource ready for review, not a suggestion in prose.

## Run locally

```bash
cd projects/monitoring-miss-replay-desk
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8130
./run.sh test && ./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no database, no state. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `scenarios.py`: seeded generator of 180 one-minute series for 8 signals (gateway 5xx and p99, Aurora CPU, connections and replica lag, pod restarts, Lambda throttles, queue age) with four incident classes, a matching quiet day, and the three alarms in place. Customer impact is p99 above 1500 ms for 3 minutes.
- `engine.py`: sustained-threshold alarm replay; signal onset by robust z-score (median and MAD of the first 45 minutes, above 6 for 3 minutes); status per signal (blind, loose, covered); alarm synthesis (threshold above the quiet-day maximum, raised until the quiet day has zero episodes); grading of any rule by fire minute, lead before impact and quiet-day episodes.
- `propose.py`: one gateway call asking for `metric=… factor=… for=…` (threshold = factor × quiet-day max, so the model does no arithmetic); parsed with a strict regex, graded by `engine.grade`, replaced by the code rule when unparseable or rejected. `narrative.py`: facts by code plus one digit-free closing sentence from the model.
- `terraform.py`: `aws_cloudwatch_metric_alarm` rendering. `evaluate.py`: per-class table and gate (cause found and proposal accepted must both be 100%); the incidents are generated with the cause planted, so it checks the method, not the model.
- LLM through the shared gateway (`LLM_GATEWAY_URL`); offline when unset. Tests: `pytest -q` (replay, classification, grading, parsing, number validation, API); lint `ruff check src tests`.
