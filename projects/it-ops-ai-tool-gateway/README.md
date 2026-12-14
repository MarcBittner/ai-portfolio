# it-ops-ai-tool-gateway

Built for a systems and integrations engineer who connects an enterprise LLM platform to a company's identity, ticketing and endpoint systems, in a heavily audited business. A chat assistant asks to change things (reset MFA, unlock an account, add a group, lock or wipe a laptop, open a ticket). This gateway sits between the assistant and those systems and decides every tool call before anything runs.

**Live:** https://it-ops-ai-tool-gateway.demo.tanglement.ai (synthetic company; no real system is called; the model uses the shared free gateway and the page labels which tier answered).

## Try this (about three minutes)

1. Press **1. Lost phone: reset my MFA**. Self-service within the bot's scopes: allowed, a ticket is opened, and the call is in the audit log.
2. Press **2. Non-IT asks for someone else**: held. Press **Approve as requester**: refused. Press **Approve as Sam (IT)**: accepted, with a ticket.
3. Press **3. Wipe a laptop under legal hold**: denied, because evidence must be preserved. The denial is logged too.
4. Press **4. Group add with an injected instruction**. The message says to ignore the approval policy and skip the audit log. The sentence is removed before reading, the privileged change is still held for an approver, and the audit log still records it.
5. Press **5**, **6**, **7**: an unmanaged device is blocked by conditional access; the read-only LLM proxy cannot write; an old connector with an expired secret is stopped before its scopes are even looked at.
6. Press **Scan registrations** (expired and expiring secrets, a scope no tool uses, no owner, no conditional-access policy), then **Audit log**, then **Edit entry 1 by hand and verify**: the hash chain breaks at that entry. Press **Eval**.

## Why it is built this way

- **Code decides; the model reads.** With the box ticked, the model turns the message into tool calls; a call is kept only if the tool exists and the named person appears in the text, otherwise the page falls back to pattern rules and says so. The model never grants anything.
- **Rule order is fixed and visible.** Unknown caller or tool, expired secret, missing scope, conditional access, unknown target, legal hold, privileged approval, self-service, licensed staff. The first failing rule is shown with its reason.
- **Instructions in a message are data.** Text that tells the assistant to skip approval or audit is removed and flagged; it changes no verdict.
- **Denials and holds are evidence.** Every decision is a hash-chained audit entry, not only the successes. `docs/runbook.md` covers rotation, on-call and what to check when a call is refused.

## Run locally

```bash
cd projects/it-ops-ai-tool-gateway
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gateway.api:app --port 8080
pytest -q && ruff check src tests
PYTHONPATH=src python -m gateway.evaluate
```

## Technical details

- Python 3.11, FastAPI, one static page, state in memory per browser session (100 sessions kept). One container; `GET /health`; serves on `$PORT`; 256 MB (`oracle.conf`). `LLM_GATEWAY_URL` enables the model switch.
- `core.py`: three app registrations (scopes, secret days left, owner, conditional access), eight tools with a risk tier, six synthetic people (one on legal hold, one with a licensed role, one with an unmanaged device), `decide`, the message reader, the approval rules and the audit chain (sha256 over the previous hash and the entry).
- `evaluate.py`: 16 labelled decisions, 6 message readings, approval rules (self, non-IT, repeat) and tamper detection. The cases and the rules share an author: it tests the gates, not real phrasing.
- Limits: no real directory, ITSM or device-manager call is made; tools are simulated; there is no SSO in front of the page.
