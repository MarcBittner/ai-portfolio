# identity-flow-poc-builder

A pilot builder for customer sign-in and agent identity. Give it a customer's discovery-call notes and the recorded samples from their pilot (a SAML assertion, OIDC authorize requests, a legacy user export, the agent's token exchanges). It generates a sign-in flow, replays recorded logins through that flow, builds the token-exchange policy for an AI agent, and writes an integration checklist. Nothing is called ready until a validator has replayed it against the samples.

**Live:** https://identity-flow-poc-builder.demo.tanglement.ai (synthetic customers; nothing real).

## Try this (about 3 minutes)

1. Press **1. Retailer: analyze the call notes**. The notes become requirements (passkeys first, 120 thousand users on bcrypt hashes, agent tokens under 10 minutes, one sensitive scope). Each risk lists the note or sample row it came from.
2. Press **2. Generate flow and validate**. The page shows the generated flow, a replay of four recorded logins (a passkey user, a user who only knows the old password, a staff member through the directory, a user who fails step-up), and nine validator checks. Open "Agent token exchange: try it", tick scopes and untick step-up to see what the agent is and is not given.
3. Press **3. Lender: why is it not ready?** The lender's pilot gateway issued a scope to a user who never held it. The page names the cause and the exchange it happened in, and marks the plan NOT READY.
4. Press **4. Apply the fix and re-run**. Before and after: the failed check goes green and the plan becomes READY.
5. Press **5. Show the eval**: six defect classes over three customers, plus the gates.

Tick the box to let the shared free model read the notes and choose the step-up factor. The page says which model answered. If its answer cannot be verified against the notes, the page says so and uses the rule choice.

## Why it is built this way

- **Code decides; the model proposes.** The flow, the replay and the READY verdict come from tested code. The model may re-read four fields of the notes (each kept only if it matches the pattern reading) and pick a step-up factor from a list the rules already allow.
- **Recorded samples are the proof.** A policy is only trusted if the pilot's own recorded traffic, replayed through it, behaves the way the success criteria say.
- **An agent never gets more than the user holds.** Issued scopes are the request, intersected with the user's grants and the tool manifest; sensitive scopes need a completed step-up; the lifetime is capped. A seeded random test hammers this rule.
- **Honest labels.** The page shows which tier answered (free hosted model, small fallback model, offline rules).

## Run locally

```bash
cd projects/identity-flow-poc-builder
pip install -e ".[dev]"
PYTHONPATH=src uvicorn idflow.api:app --port 8080     # http://127.0.0.1:8080
pytest -q && ruff check src tests
```

Set `LLM_GATEWAY_URL` to use the model switch. Without it the page runs on offline rules.

## Technical details

- Python 3.11, FastAPI. Static page, in-memory data, no database. One container; `GET /health`; serves on `$PORT`; 256 MB (`oracle.conf`).
- `corpus.py`: three synthetic customers (consumer retail on passkeys, a multi-tenant B2B product with per-tenant directories, a lender). Each has notes and a config of recorded samples: user export rows with hash algorithm, SAML assertions, OIDC authorize requests, tool manifest, per-user grants, recorded token exchanges and recorded logins. `inject` adds one known defect; the lender ships with `scope_escalation`.
- `flow.py`: pattern extraction from the notes; the flow definition (identify, route by domain, directory sign-in, primary factor with fallback, legacy password with lazy migration, progressive profile asking one field per login, step-up, session or deny); a graph check (every step reachable, every step reaches a terminal, step-up before the session); the mock login runner; the token exchange (request AND grants AND manifest, step-up gate, lifetime cap, an `act` claim naming the agent as in RFC 8693 delegation); the generated backend sketch, which must parse.
- `health.py`: six diagnoses (`saml_audience_mismatch`, `redirect_uri_wildcard`, `weak_hash_migration`, `scope_escalation`, `token_lifetime_excess`, `stepup_bypass`), each with evidence rows and a fix, plus the risk list with sources. Hash support is a fixed list (bcrypt, pbkdf2, scrypt, argon2) in `SUPPORTED_HASHES`; change it to match the target provider.
- `agent.py`: field-by-field model confirmation, the factor pick (pick must be in the allowed list; numbers in its reason must exist in the notes), the nine validator checks, the checklist, fix and re-run.
- `evaluate.py`: 3 customers x 7 conditions (clean plus six defects). Gates: no defective case is READY, every clean case is READY, diagnosis equals the injected defect with no extras, the fix restores READY, and 2,000 seeded random exchanges never break the issuing rule. The defects come from this repo's generator, so the eval tests the diagnoser and the gate, not how common these defects are in the wild.
- Limits: the SAML check covers audience, recipient, signature flag and age on recorded assertions, not XML signature validation. Mock endpoints are in-process; no real identity provider is called. Group-to-role mapping and SCIM provisioning are named in the risk list but not exercised by the samples.
- LLM calls go through the shared gateway (`LLM_GATEWAY_URL`); on the CPU fallback model the page labels the answer. `prewarm.py` prints the guided-path requests for the gateway's pre-warm file.
