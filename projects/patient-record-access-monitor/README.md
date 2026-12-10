# Patient record access monitor

Who opened a patient's chart without a reason to? This demo reads two weeks of access logs from a made-up virtual care practice, cuts 553 chart opens down to 5 cases worth a person's time, explains each one, and shows the control that would have stopped it.

**Live demo:** https://patient-record-access-monitor.demo.tanglement.ai

![Cases ranked by risk](docs/screenshot.png)

## Try it (about 3 minutes)

1. Read the top three cases: a bulk export at 4am, a nurse reading a relative's pregnancy history, a therapist reading a coworker's notes. Press **Explain with AI** on one.
2. Open **Looked odd, was fine**. A 2am read after a patient's message, an emergency read with a written reason and a shift cover are all left alone.
3. Under **Close it**, tick the three controls. The same two weeks are replayed: 55 accesses refused, no legitimate one blocked.

## Why it is built this way

- **A care reason, not a clock.** A practice that runs around the clock reads charts at night. Flagging after-hours access buries the reviewer in innocent rows and still misses a daytime incident; the scorecard on the page shows both.
- **Few cases, ranked.** Log lines are grouped into one case per incident, so the reviewer sees what to do first.
- **Every alert ends in a control.** Care-reason checks with a break-glass path, narrow service tokens and an export limit turn a finding into something that cannot happen again.
- **Rules decide, the model explains.** A language model only rephrases the explanation. Code rejects it if it adds a number, guesses a motive or tries to clear the alert.

## Run it locally

```bash
pip install -e .[dev]
uvicorn pram.api:app --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database; all data is synthetic, seeded and in memory.
- `seed.py`: staff, patients, dated care reasons (care team, open claim, appointment, on-call page, shift cover) and the access log, with five planted incidents and three legitimate look-alikes.
- `monitor.py`: signals per event (no care reason, personal link, ended relationship, bulk export, service account out of scope, sensitive section), additive scores, grouping into cases, and `replay`, which runs the log through the chosen controls.
- Evaluation (`GET /api/eval`, `python -m pram.evaluate`): a hand-typed list of the planted incidents, scored for the monitor and for an after-hours rule. It is a regression check on seeded data, not a measure of accuracy on real logs.
- Model calls go through a shared gateway (`LLM_GATEWAY_URL`). Without it the code-written explanation is shown and the page says so.
- Not covered: streaming ingestion, learned per-user baselines, real identity or EHR connectors, authentication.
