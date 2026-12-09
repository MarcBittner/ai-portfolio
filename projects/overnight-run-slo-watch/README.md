# overnight-run-slo-watch

Overnight batch pipelines make a decision for every animal on every farm and must land those decisions in the farm's own software by a deadline. Nobody is awake to see a run that never started, went quiet, will finish at 05:40 or was refused by the farm's software. This page reads the run log and decides who should be woken, who gets a ticket and who is left alone. A second gate decides whether a staging run on replayed farm data may be promoted.

**Live:** https://overnight-run-slo-watch.demo.tanglement.ai · all farms, herds and logs are made up; sending an alert is simulated.

## Try this (about three minutes)

1. **The run never started.** The page opens here. Queued for 00:30, now 00:48, nothing running. Press **Run it**: page now, with the minutes late and the first thing to check. Press **Send alert (simulated)**.
2. **A stage went quiet.** Scoring reported 34%, then nothing for an hour: page, citing the last heartbeat.
3. **Running, but too slowly.** Nothing is wrong except the pace; the finish projects 68 minutes past 05:00. Page while there is time to act.
4. **A stage failed.** The farm's upload lost a column. The page names the stage and the minutes left.
5. **Decided, but not delivered.** The farm software refused all three attempts. The alert cites every attempt.
6. **Landed, but late.** 05:42 against a 05:00 deadline: a ticket, not a page, because nobody can fix it tonight.
7. **On track** and **Landed on time:** no alert. **Staging run changes too many decisions** (9.2% against a 2.0% tolerance) blocks promotion; **Staging run matches production** (0.4%) lets it through.
8. **Bad alerts.** Nine wrong alerts: paging for a healthy run, paging for a late landing, calling a slow run stalled, the wrong number of minutes, a heartbeat that does not exist, one failed attempt out of three, the wrong stage, waving a regression through, blocking a clean commit. Each is rejected with the reason.
9. **Ask the model first** has the shared small model propose the alert instead. The page shows which model answered, and falls back to the code's answer if the reply does not pass.

## Why it is built this way

- The pipeline is not a request-serving service. The question is not "was it fast" but "did the run start, finish and land by time T", so the alerts are about start, silence, projected finish and delivery.
- A page should reach a person while there is still time to act. Projecting the finish from stage progress is what separates "slow but fine" from "will miss", and a late landing is a ticket because paging after the fact fixes nothing.
- The alert is a claim about a log, so it is checked against the log: every cited event must exist, the numbers must match, and a missed delivery must cite every failed attempt.
- Staging on every commit is only useful if a regression in the output, not only a failing test, stops the release.

## Technical details

- **Rules** (`src/gate/domain.py`): staging flip rate against tolerance; then delivered on time or late; stage failure; failed delivery attempts; no start after 15 minutes of grace; no event from the current stage for 20 minutes; projected finish (stage start plus elapsed divided by progress, plus the typical time of the stages after it) against the deadline.
- **Verifier:** events exist, alert type, stage, the number and the deciding events all equal what is re-derived from the log. A model proposal is shown only if it passes; otherwise the code's answer is shown with the reason.
- **Eval:** `GET /api/eval` runs every case and every bad alert offline (19 checks) and exits non-zero on failure through `python -m gate.evaluate`. The rules and the verifier share one derivation, so the eval proves the checks reject the listed mistakes, and the model path is where a different answer can appear.
- **Stack:** Python, FastAPI, one static page. Synthetic logs shaped like a staged batch workflow (scheduled, stage start, heartbeat, stage ok or fail, delivery attempt); no queue, database or farm system is called. State is in memory.
- **Model:** through the shared gateway (`LLM_GATEWAY_URL`); the tier that answered is shown on the page.
- **Run locally:** `pip install -e .[dev]`, `pytest -q`, `uvicorn gate.api:app --port 8080` with `PYTHONPATH=src`.
