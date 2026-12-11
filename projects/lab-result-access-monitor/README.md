# Lab result access monitor

Who opened a patient's tumor sequencing or germline results without a reason to? This demo reads two weeks of access logs from a made-up cancer diagnostics lab, cuts 553 record opens down to 5 cases worth a person's time, explains each one, and shows the back-end control that would have stopped it.

**Live demo:** https://lab-result-access-monitor.demo.tanglement.ai

Variant of [patient-record-access-monitor](../patient-record-access-monitor) with lab staff, lab data sections and lab reasons for access. The detection, scoring and replay code is the same.

## Try it (about 3 minutes)

1. Read the top three cases: a bulk export of patient records at 4am, a lab technician reading a relative's germline test results, a technician reading a coworker's tumor sequencing report. Press **Explain with AI** on one.
2. Open **Looked odd, was fine**. A 2am read after an overnight sequencing run failed QC, a break-glass read while the treating oncologist was on the phone, and a shift cover are all left alone.
3. Under **Close it**, tick the three controls. The same two weeks are replayed: 55 accesses refused, no legitimate one blocked.

## Why this fits a senior back-end role on a lab web app

- **Secure, auditable systems for sensitive data.** Every record open is checked against a dated reason (assigned case, on-call page, claim, specimen pickup), and the audit answer is a short ranked list a compliance reviewer can act on.
- **Database and API design.** Access reasons are data with start and end days, not code paths; the API serves cases, cleared reads, a replay of the log under chosen controls, and a scorecard.
- **Workflow automation.** The three controls (case assignment or break-glass on open, scoped service tokens, an export limit with a second approver) are the kind of rule a back end enforces for lab technicians, client services and integrations alike.
- **Plain explanations.** A model may rephrase a case for a mixed scientific, medical and engineering audience; code rejects any text that adds a number, guesses a motive or clears the alert.

## Why it is built this way

- **A reason, not a clock.** Sequencers run overnight, so a lab reads results at night. Flagging after-hours access buries the reviewer in innocent rows and still misses a daytime incident; the scorecard on the page shows both.
- **Few cases, ranked.** Log lines are grouped into one case per incident, so the reviewer sees what to do first.
- **Every alert ends in a control.** Case-assignment checks with a break-glass path, narrow service tokens and an export limit turn a finding into something that cannot happen again.
- **Rules decide, the model explains.** A language model only rephrases the explanation. Code rejects it if it adds a number, guesses a motive or tries to clear the alert.

## Run it locally

```bash
pip install -e .[dev]
uvicorn pram.api:app --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database; all data is synthetic, seeded and in memory.
- `seed.py`: staff, patients, dated access reasons (assigned case, open claim, specimen pickup, on-call page, shift cover) and the access log, with five planted incidents and three legitimate look-alikes.
- `monitor.py`: signals per event (no case assignment, personal link, ended relationship, bulk export, service account out of scope, sensitive section), additive scores, grouping into cases, and `replay`, which runs the log through the chosen controls.
- Evaluation (`GET /api/eval`, `python -m pram.evaluate`): a hand-typed list of the planted incidents, scored for the monitor and for an after-hours rule. It is a regression check on seeded data, not a measure of accuracy on real logs.
- Model calls go through a shared gateway (`LLM_GATEWAY_URL`). Without it the code-written explanation is shown and the page says so.
- Not covered: streaming ingestion, learned per-user baselines, real identity or LIMS connectors, authentication.
