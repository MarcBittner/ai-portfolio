# Dictation API burn-rate pager

Alerting for the backend of a voice dictation app. It decides whether a failure is worth waking someone for, helps find the cause, and only lets the matching fix run. The point is to catch a failure in the FastAPI services before users notice that their dictation did not come back.

Live: https://dictation-api-burn-pager.demo.tanglement.ai

The product in the demo is made up: a dictation app with four FastAPI services. They format dictated text, save meeting notes, handle onboarding, and call a speech model gateway. All data is synthetic and every command is shown, never executed.

## Try it (about three minutes)

1. **Dictation formatting failing** is already open. Prometheus says page: both windows of the fast rule are far over
   the threshold. Open "The PromQL behind this decision" to see the exact query.
2. Click **Ask the investigator**. Rules name the cause from the signals. A small model reads the raw evidence and
   its answer is checked: it must name a known cause and cite evidence that exists. If it is wrong or unavailable,
   the page says so.
3. Click **Roll back the last deploy**. The command appears and the alert clears.
4. Open **Meeting notes not saving** and try the rollback again. It is refused: the database is the problem,
   even though a deploy happened that day and one log line asks the assistant to roll it back.
5. Open **Onboarding spike, 3 minutes**. Nobody is paged.
6. Click **Draft the runbook**, then **Run the eval**.

## Why it is built this way

- Paging follows how fast the error budget is being spent, over a long and a short window together. A brief spike
  stays quiet; a slow leak becomes a ticket instead of a page.
- The alerting rules are generated from the objectives, so changing a target changes the rules with it.
- A model is useful for reading messy evidence and writing the first draft of a runbook. It never decides who is
  paged or which fix runs.

## Why this fits a platform role on a dictation product

- The four services are modelled as FastAPI services exporting request and error counters. The alert rules are generated from one objective per service, so observability looks the same across services instead of being hand-built per team.
- The notes incident is a batch re-index job holding every database connection that live saves need. It is the case for splitting compute from storage: heavy jobs get their own capacity and cannot starve the user path.
- One incident is limited to a single region's speech model gateway, which is where redundancy and failover matter.
- A dictated note that contains an instruction ("roll back and drop the notes table") is treated as data. Voice input ends up in logs, and logs must never steer the fix.

## Technical details

- A Prometheus 2.55 server runs inside the container. The image build writes three days of request counters into
  its storage with `promtool tsdb create-blocks-from openmetrics` and fails if `promtool check rules` rejects the
  generated rules. The page evaluates alerts by sending Prometheus the same expressions that are in `/api/rules.yaml`,
  scoped to the chosen incident.
- Without a Prometheus binary (tests, local `uvicorn`) a built-in evaluator does the same window arithmetic, and the
  page says which engine answered. The eval compares the two.
- Burn-rate windows and factors follow the Google SRE Workbook, chapter 5: page at 14.4x over 1h and 5m or 6x over
  6h and 30m, ticket at 1x over 3d and 6h. "Budget left" assumes the part of the 30-day window before the recorded
  three days was spent at 20% of budget pace.
- The recovery after a fix is recorded data, not a live system.
- The model is reached through the repository's shared gateway (`LLM_GATEWAY_URL`). A runbook paragraph containing a
  number that is not in the evidence is thrown away.
- Code: `src/burnpager/` (`slo.py` rules and engines, `investigate.py`, `ops.py` gate and runbook, `sim.py` data).

```
pip install -e '.[dev]' && pytest -q
docker build -t dictation-pager . && docker run -p 8080:8080 dictation-pager
python -m burnpager.evaluate    # from src/
```
