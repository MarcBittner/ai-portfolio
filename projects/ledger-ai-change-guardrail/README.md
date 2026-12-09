# ledger-ai-change-guardrail

![Guardrails for AI-written changes to a payments backend](docs/screenshot.png)

When coding agents write a growing share of the pull requests into a payments backend, the platform team owns the guardrails that keep that change safe. This page routes each pull request, described by plain facts (lines changed, whether it touches a money-movement path, whether an idempotency test, tests and a rollback script exist), to a fast lane, a platform review or a block. A model proposes the route and the rules that fired; code recomputes both and rejects a proposal that waves through a payout retry with no idempotency test. Applying the routing is simulated.

**Live:** https://ledger-ai-change-guardrail.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Five AI-assisted changes in one day.** Press "Run it": the payout retry without an idempotency test is blocked, the untested endpoint is blocked, the migration and the 450-line refactor go to review, the docs change takes the fast lane.
2. **Card authorization path.** The same path with and without its idempotency test lands in different lanes.
3. **A migration that cannot be undone** is blocked until it has a rollback script.
4. **Docs and small tests only.** Nothing to gate.
5. **Bad proposals.** Five wrong routings (a payout retry waved through, an untested change sent to review, a missing rule, an irreversible migration sent to review, a skipped change). Each is rejected with the reason.

## Why it is built this way

- Agent-written code changes the volume and shape of what arrives, not the cost of a double payout, so the guardrail is a written rule per risk.
- The routing is about facts the platform already has, so it runs on every pull request without a person reading each diff.
- Every verdict names the rules that fired, so a team can argue with the rule instead of the verdict.

## Run it locally

```bash
cd projects/ledger-ai-change-guardrail
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules:** block = money path without an idempotency test, code without tests, migration without rollback; review = migration, money path, over 400 lines; otherwise fast.
- **Verifier:** all changes routed; the list of fired rules and the route equal the recomputed values.
- **Scope:** facts are supplied; the demo does not read a real repository.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
