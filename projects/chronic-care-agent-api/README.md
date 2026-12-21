# chronic-care-agent-api

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-Pydantic%20v2-009688.svg) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)

**Live:** https://chronic-care-agent-api.demo.tanglement.ai

The backend behind an AI agent that helps manage a chronic disease under a doctor's supervision. The agent is the easy part. This shows the part that has to be right: pulling patient data from an outside health system that sometimes fails, refusing data that cannot be true, deciding in code what is urgent, letting a model write the patient message, and making a clinician sign off before anything goes out.

## Try it (about 3 minutes)

1. Open the page and pick **Priya Raman**. The simulated outside FHIR service fails twice with a 503; the backend retries and succeeds on attempt 3. A 48 mg/dL glucose reading is flagged **urgent**.
2. Pick **Sam Whitfield**. Two readings are held back with reasons (a glucose of 5000 and a result in the wrong unit), and the high blood pressure is flagged.
3. Press **Draft message**. A model writes a short patient note. Code checks it: no dosing or medication advice, no numbers that are not in the patient's data. If it fails, a safe template is used and the page says so.
4. In the review queue, press **Approve**, or press **Edit to add "double the dose"** and watch the safety check refuse it.
5. Read the audit trail below; every sync, draft and decision is logged with a request id. `/docs` shows the typed REST API and `/metrics` the counters.

## Why it is built this way

- Urgency comes from plain rules, never from the model. The model only drafts wording.
- Every model draft is checked before it is kept, and a clinician's edits go through the same check.
- Urgent drafts are marked for a physician; nothing is ever sent automatically.
- The outside service is treated as unreliable: bounded retries, then a clear 502.

## Technical details

- Python 3.11, FastAPI, Pydantic v2 models, type hints throughout; `ruff` and `pytest` in CI.
- `fhir_source.py` plays a third-party FHIR R4 endpoint (Patient, Observation Bundle, LOINC codes for HbA1c, glucose, systolic BP). `sync.py` parses to typed models, validates unit and plausible range, and quarantines the rest.
- `agent.py` calls the shared LLM gateway (`LLM_GATEWAY_URL`) through `llm.py`; with no model, the template answers and the draft records why.
- Observability: request-id middleware, one JSON log line per event (`/api/events`), Prometheus-format `/metrics`.
- Container: `Dockerfile`, `PORT`, `GET /health`, 128 MB. State is in memory; `POST /api/reset` clears it.
- All patients and readings are synthetic.
