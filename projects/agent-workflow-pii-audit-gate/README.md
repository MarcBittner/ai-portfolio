# agent-workflow-pii-audit-gate

![Agent workflow PII and audit gate](docs/screenshot.png)

An AI agent that touches customer records is only shippable if it keeps PII where policy says and leaves an audit trail. This page checks one agent run, the list of tool calls with the sink each one writes to and the fields it touches. A model proposes which calls leak unmasked PII to an open sink (an LLM vendor, Slack, an app log, a ticket comment) and which PII writes to the core store lack an audit entry. Code applies the sink policy to every call, checks both lists and the release verdict, and rejects any proposal that disagrees. Releasing is simulated.

**Live:** https://agent-workflow-pii-audit-gate.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Dispute triage agent.** Press "Run it": the email goes to the LLM vendor unmasked, and the CRM write has no audit entry.
2. **KYC document agent.** A date of birth and SSN go to the vendor and an SSN lands in the debug log.
3. **Payroll sync agent.** Every store write is audited, but a phone number is pasted into a ticket comment.
4. **Clean run.** Nothing to fix, so no change is proposed.
5. **Bad proposals.** Five wrong reviews (a leak waved through, a masked call flagged, a ticket comment missed, leaks found but released, an invented call). Each is rejected with the reason.

## Why it is built this way

- PII handling is a rule check, so code decides it and the model only explains it.
- The four open sinks are where agent workflows usually leak: prompts, chat, logs, tickets.
- Each fix names the guardrail that keeps it fixed (masking, a prompt-regression test, an audit entry, an architecture decision record).

## Run it locally

```bash
cd projects/agent-workflow-pii-audit-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Policy:** unmasked PII fields are ssn, dob, account_number, email, phone; a field written name:masked is masked.
- **Rules:** unmasked PII to slack, app_log, llm_vendor or ticket_comment is a leak; unmasked PII to core_db or crm without an audit entry is an audit gap; release only when both lists are empty.
- **Verifier:** ids exist in the run, both lists and the verdict equal the recomputed values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
