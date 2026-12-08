# Process to BPMN deployment desk

A small working model of the first weeks of putting a process-automation product into a company: someone describes a business process in plain words, the tool turns it into executable BPMN, the process runs against an old system that behaves badly, and the broken connection is diagnosed and fixed behind a human approval.

Live: https://process-to-bpmn-deployment-desk.demo.tanglement.ai

## Try it (about 3 minutes)

1. Click **Insurance claim**, then **Generate BPMN**. The text becomes a diagram and Camunda-style BPMN 2.0 XML, with connector job types and a FEEL condition (`= claim_amount > 5000`).
2. Click **Vague condition**. The tool refuses: "looks suspicious" cannot be run, so it says so instead of guessing.
3. Back on the claim, press **For engineers** and **For business leads**. Tick "use the model" to have the shared free model write the explanation. The page says which tier answered.
4. In step 3 pick the fault **date format differs** and **Run**. The process stops with an incident at the policy lookup. The log, the class (`schema_mismatch`), the explanation and an exact config patch appear.
5. **Approve patch**, **Run** again: the process completes. The audit table and the playbook now each hold one entry. Try the other three faults (error hidden in HTTP 200, slow responses, expired token), and **Show eval** at the bottom.

## Why it is built this way

- Code decides, the model explains. The parser, the BPMN validator, the runner, the incident classifier and the patches are plain tested code. The model only words the explanation, and its text is rejected if it states a number that is not in the facts it was given.
- Nothing is changed without a person. A patch is proposed, shown, approved or rejected, and logged.
- Honest labels. Every model answer shows its tier; the free tier is a small model and sometimes gets the order of steps wrong, which is why the template explanation is always one click away.
- Fixed sample inputs mean the same requests every time, so the shared gateway can serve them from its cache.

## Technical details

- Python 3.11, FastAPI, one static page, in-memory state per browser session, no database. One container, 256 MB, `GET /health`, `$PORT`.
- `parse.py`: sentence rules to a step model (service task, AI agent task, user task, exclusive gateway). Conditions must be `<variable> over|under|at least|at most <number>`; anything else is rejected.
- `bpmn.py`: graph, structural validation (one start, reachability, no dead ends, gateway conditions, job types), BPMN 2.0 XML with `zeebe:taskDefinition`, and an SVG layout.
- `legacy.py` and `engine.py`: a simulated fixed-width policy system with four faults, and a token walk with connector config (timeout, retries, date format, error-in-200 check, token refresh).
- `diagnose.py`: regex classes over the incident log, config patches, runbook lines. `narrate.py`: gateway call plus output validation.
- `evaluate.py`: 5 generation checks and 14 labelled incident logs (including paraphrased Java-style lines and a healthy log); `GET /api/eval` prints per-class recall and precision and rechecks that every patch fixes its fault.
- Tests: `pytest -q` (offline, no network). Lint: `ruff check src tests`.
- Run locally: `pip install -e .[dev]`, `PYTHONPATH=src uvicorn bpmndesk.api:app --port 8080`. Set `LLM_GATEWAY_URL` to enable the model switch.
- The simulation does not talk to a real Camunda cluster; the XML is meant to load in a modeler.
