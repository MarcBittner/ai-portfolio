# OneChronos demo: auction-cycle operations board with a durable failover workflow

A synthetic periodic-auction venue ("Smart Market", invented) where the thing that must not fail is the auction cycle and its cut-off. Three screens:

1. **Cycle board**: an auction every 3 s on the on-prem matching node (seeded log of 500 cycles, 3 missed cut-offs; the board starts at cycle 420 so the third miss arrives live). Matched, unmatched and missed cut-off counts, standby replica lag against the 5 s data-loss limit, and a health state. Inject any of 9 incidents; a site outage makes every auction miss its cut-off.
2. **Failover workflow**: a planner proposes a plan, a gate (plain code) refuses or adds steps, and the approved plan runs as a **Temporal workflow on a real Temporal dev server** (Python SDK): quiesce at the cycle boundary, verify replica lag, promote the cloud standby, smoke test, cut over DNS, resume auctions. The cutover waits for an operator approval signal. Kill the worker at any point and the workflow resumes from the last completed step on the next worker; the "worker crash mid-promotion" scenario does this to you. A reckless plan is refused by the gate; "run without the gate" shows the activity itself refusing to promote a lagging standby.
3. **Evidence**: measured recovery time and data-loss window against targets (RTO 600 s, one cycle), Ansible check-mode drift output and the Terraform plan summary for the standby, a gate evaluation over all 9 incidents against a reckless plan, and the Ansible, Terraform and Temporal files.

## Why this fits OneChronos

The Senior DevOps role names Ansible, Terraform and Temporal, on-prem plus cloud, monitoring, CI/CD and compliance, for a venue that matches securities by periodic auction instead of a latency race. The failure that matters there is a missed auction or a lost cycle, not generic downtime, so the demo is built around the cycle and its cut-off: quiesce at a cycle boundary, bound the data-loss window to a number of cycles, and make the cutover a signed-off step in a durable workflow rather than a runbook someone follows at 3 a.m.

## What is real and what is simulated

- Real: the Temporal server (the dev server from the Temporal CLI, started by the app), workflow, worker, signals, history, retries and resume-after-worker-loss; the gate code.
- Simulated and labelled: the venue, its data, the step durations ("simulated seconds"), and the Ansible and Terraform outputs (rendered from the scenario signals; nothing is executed). The planner is a built-in stand-in for a model.
- The worker stops after the in-flight step drains (graceful shutdown), then resumes on the next worker. It does not model a hard process kill during a step.

## Run

```
pip install -e ".[dev]"
uvicorn auction_ops.api:app --port 8080
```
First start downloads the Temporal CLI once (set `TEMPORAL_DEV_DIR` to cache it) or point `TEMPORAL_ADDRESS` at an existing server. `STEP_DELAY_S` (default 1.0) sets the real time per workflow step. `/health` reports the engine state. `POST /api/reset` restores the seeded state. `pytest` runs the suite, including the workflow tests against the dev server.
