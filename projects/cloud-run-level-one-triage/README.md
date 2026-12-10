# Level-one triage for services on Cloud Run

![triage page](docs/screenshot.png)

An alert arrives. This does the first ten minutes of on-call work: it decides whether anyone should be woken, how bad it is, what most likely broke, and writes the hand-off.

**Live:** https://cloud-run-level-one-triage.demo.tanglement.ai · the telehealth platform is fictional, all traffic is synthetic, and no command is executed.

## Try it (about three minutes)

1. **Patients wait to join video visits** is already open. The average latency is inside the target; p99 is far outside it. The burn rate pages, the cause is Cloud Run cold starts, and the proposed fix is a Terraform change.
2. Press **Write the incident summary**. A model drafts it; the page says whether the draft passed the checks.
3. Open **Refill requests are failing**. SEV1: a new revision is erroring, and the rollback command is shown with the PagerDuty event that would be sent.
4. Open **Three-minute error spike**. Nobody is paged.
5. Open **A deploy and a database slowdown at once**. Neither cause is proven, so it does not guess; it pages the incident commander with both.
6. Press **Run the eval**.

## Why it is built this way

- **Percentiles, not averages.** A service can look healthy on average while one patient in a hundred waits five seconds.
- **Page on error budget burn.** A long and a short window must both be over the limit, so a spike that is already over wakes nobody.
- **Code decides, the model writes.** Severity, routing and cause come from rules over the evidence. The model only writes the summary, and it is thrown away if it states a number it was not given or names another cause.
- **Unsure means ask a person.** A cause needs enough evidence and a clear lead over the next one.

## What it does not do

It reads generated telemetry, not Cloud Logging or Cloud Monitoring, and it builds the PagerDuty event without sending it. The eval replays the same incident types with new traffic, so it shows the rules are stable, not that they cover incidents nobody has seen.

## Technical details

Python 3.11, FastAPI, one static page, no database.

- `sim.py` generates six hours of requests per incident (latency, status, cold start, revision, time in Firestore).
- `triage.py` computes percentiles and multi-window burn rates against a 99% objective, scores four causes, and builds severity, routing and the PagerDuty Events v2 payload.
- `summary.py` calls the shared model gateway (`LLM_GATEWAY_URL`) and checks the draft; without a model it uses a template and says so.

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn l1triage.api:app --port 8080
```
