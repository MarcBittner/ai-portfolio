# commission-run-slo-watch

A commission platform runs one job per customer every night: sync deals from the customer's CRM, credit them to reps and territories, calculate every rep's commission, and publish the payout file to that customer's payroll system before its cutoff. Nobody is awake to see a customer's job that never started, went quiet, will finish at 05:40 or was refused by payroll. This page reads each job log and decides who should be woken, who gets a ticket and who is left alone. A second gate decides whether a release may be promoted after replaying it on real plans.

**Live:** https://commission-run-slo-watch.demo.tanglement.ai · all customers, reps and logs are made up; sending an alert is simulated.

## Try this (about three minutes)

1. **The job never started.** The page opens here. Queued for 00:30, now 00:48, nothing running: the customer's queue is throttled behind another customer's backfill. Press **Run it**: page now, with the minutes late and the first thing to check. Press **Send alert (simulated)**.
2. **A stage went quiet.** Calculation reported 34%, then nothing for an hour: page, citing the last heartbeat.
3. **Running, but too slowly.** A plan change tripled the crediting rules; the finish projects 68 minutes past 05:00. Page while there is time to act.
4. **A stage failed.** The CRM sync lost a field the plan depends on. The page names the stage and the minutes left.
5. **Calculated, but not in payroll.** The payroll API refused all three attempts with a 401. The alert cites every attempt.
6. **Landed, but late.** 05:42 against a 05:00 cutoff: a ticket, not a page, because nobody can fix it tonight.
7. **On track** and **Landed on time:** no alert. **Staging replay changes too many payouts** (9.2% of reps against a 2.0% tolerance) blocks the release; **Staging replay matches production** (0.4%) lets it through.
8. **Bad alerts.** Nine wrong alerts: paging for a healthy job, paging for a late landing, calling a slow job stalled, the wrong number of minutes, a heartbeat that does not exist, one failed attempt out of three, the wrong stage, waving a regression through, blocking a clean release. Each is rejected with the reason.
9. **Ask the model first** has the shared small model propose the alert instead. The page shows which model answered, and falls back to the code's answer if the reply does not pass.

## Why this fits a core platform engineering manager role

Customer job processing is a platform building block: every product team depends on it, and customers feel it the morning after. The questions a platform team owns are the ones this page answers: is each customer's job inside its SLO, is one tenant starving another, who gets paged and who gets a ticket, and does a release change what customers are paid before it ships. The rules are written down and tested, so the alerting policy is something a distributed team can read, review and change asynchronously, not tribal knowledge.

## Why it is built this way

- The job is not a request-serving service. The question is not "was it fast" but "did the customer's payouts reach payroll by the cutoff", so the alerts are about start, silence, projected finish and publish.
- A page should reach a person while there is still time to act. Projecting the finish from stage progress is what separates "slow but fine" from "will miss", and a late landing is a ticket because paging after the fact fixes nothing.
- The alert is a claim about a log, so it is checked against the log: every cited event must exist, the numbers must match, and a failed publish must cite every attempt.
- A staging replay is only useful if a change in what reps are paid, not only a failing test, stops the release.

## Technical details

- **Rules** (`src/gate/domain.py`): staging payout-change rate against tolerance; then published on time or late; stage failure; failed publish attempts; no start after 15 minutes of grace; no event from the current stage for 20 minutes; projected finish (stage start plus elapsed divided by progress, plus the typical time of the stages after it) against the cutoff.
- **Verifier:** events exist, alert type, stage, the number and the deciding events all equal what is re-derived from the log. A model proposal is shown only if it passes; otherwise the code's answer is shown with the reason.
- **Eval:** `GET /api/eval` runs every case and every bad alert offline and exits non-zero on failure through `python -m gate.evaluate`. The rules and the verifier share one derivation, so the eval proves the checks reject the listed mistakes, and the model path is where a different answer can appear.
- **Stack:** Python, FastAPI, one static page. Synthetic logs shaped like a staged per-tenant job (scheduled, stage start, heartbeat, stage ok or fail, publish attempt); no queue, CRM or payroll system is called. State is in memory.
- **Model:** through the shared gateway (`LLM_GATEWAY_URL`); the tier that answered is shown on the page.
- **Run locally:** `pip install -e .[dev]`, `pytest -q`, `uvicorn gate.api:app --port 8080` with `PYTHONPATH=src`.
