# Hosting fleet health watch

A working console for the people who sit between hosting support and engineering. It watches an hour of metrics from twelve servers of a managed WordPress hosting platform (eight web nodes, two database nodes, two Redis cache nodes), spots trouble before a threshold is crossed, and turns each alert into an investigation: probable cause, the evidence, the commands to run next, and a status update safe to send to customers.

## Try it (about 3 minutes)

1. Open the page and drag the clock to **minute 45**. `web-07` shows a warning: its response time and PHP-FPM worker usage have left their own baseline, although no limit has been crossed. Nothing else is alerting, including the one-minute CPU spike on `web-03`, which is correctly ignored.
2. Drag the clock to **minute 59**. The same node is now critical, `db-02` has a disk forecast, and `cache-01` is evicting keys.
3. Click the `web-07` alert. Read the cause (worker pool exhausted while CPU has room), the evidence, the commands, and the customer update draft.
4. Click `db-02` and `cache-01` alerts to compare. Click any server row to chart its metric.

## What it checks

- Health, availability and performance of web, database and cache nodes: 5xx rate, time to first byte, PHP-FPM pool use, memory, disk, Redis evictions.
- Early degradation: each metric is compared with the node's own first 20 minutes, and flagged when it stays far outside that for five minutes.
- Capacity: disk growth is fitted over the last 20 minutes and reported as time until full.
- Alert noise: a limit must stay breached for three minutes, so a single spike does not page anyone.

## Technical details

Python 3.11, FastAPI, one static HTML page, no database, no model calls. Data is generated deterministically in `src/hfw/fleet.py` (seeded), with three injected faults and one false-alarm spike. Detection is in `detect.py`, the cause rules and status-update text in `investigate.py`. Endpoints: `GET /health`, `/api/fleet?minute=`, `/api/server/{id}`, `/api/investigate?alert_id=&minute=`. The cause rules are a fixed signature table, not a model; unmatched alerts say so. Tests: `pytest` in this folder.
