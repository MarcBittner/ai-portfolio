# UM agent go-live desk

A small tool for one question: is a prior authorization agent safe to put in front of a health plan's reviewers,
and does it keep working when the plan's systems do not? All data is made up. It is not medical advice.

Live demo: https://um-golive-desk.demo.tanglement.ai

1. The agent reads a request from four stand-in systems, getting only the fields it needs, and finds the policy.
2. It quotes the note for each criterion. It recommends approval or a clinician's review, never a denial.
3. A nurse approves or escalates; only a medical director denies. Decisions are written back once.
4. An outage is retried, then handed to a person; a write waits in an outbox.
5. Twelve labelled cases gate a version, with rollback. The graders are rules.
6. Read tools are also offered over the Model Context Protocol at `POST /mcp`.

Python, FastAPI, plain JavaScript. No language model is called: the reading is done by fixed rules. The role menu
is open to every visitor so the checks can be tried; it is not a sign-in. Back-off times are shown, not waited.

## Run

```
pip install -e ".[dev]"
uvicorn umdesk.main:app --app-dir src --port 8080
pytest
```
