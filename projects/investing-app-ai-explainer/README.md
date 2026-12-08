# investing-app-ai-explainer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

The backend slice of a consumer investing app, with one AI feature: a plain-English answer to "what happened to my money this month?" It runs on synthetic data for two fictional customers.

**Live:** https://investing-app-ai-explainer.demo.tanglement.ai

## What it shows

- **A ledger you can trust.** Deposits, purchases, dividends, fees and card round-ups sit in a normal relational schema. Every figure on the page is computed by code, in integer cents.
- **A model that only phrases.** The explainer gives the model a finished draft and asks it to say the same thing in friendlier words. Code then checks every number in the reply against the ledger and rejects advice language. If the reply fails, the page shows a deterministic template and says why.
- **Advice is refused by a rule.** "Should I buy more?" never reaches a model. Questions about the account are answered from the ledger.
- **Reversible.** Each explanation is a versioned row. Reject one and the previous version comes back. Both actions are in an audit log.
- **A bank link that quietly stopped.** One connection reports "good" but has not refreshed in nine days. The page flags it, and the explainer warns that figures may be incomplete.
- **Sensitive data handled on purpose.** Bank access tokens are never returned (only the last four characters) and are scrubbed from logs. A customer asking for another customer's rows gets a 404 and an audit entry.

## Try it (three minutes)

1. Open the live link. **Account** shows Ana's November figures and the stale connection.
2. Click **Explain this month**. The label under the text says which model wrote it, or why the template was used instead. Click it a second time, then **Reject** the newer one: the earlier version returns.
3. **Ask** tab: click "Should I buy more of the index fund?" (refused), then "What fees was I charged?" (answered from the ledger).
4. **Safety and audit** tab: read your own rows, then the other customer's. Watch the audit log.
5. **Database** tab: the monthly query's plan with and without the index. **Quality and patches** tab: the eval table and a dependency patch check.

The model comes from the shared free gateway, which on this host is a small CPU model, so a reply can take from 10 seconds to a minute when the box is busy, and the wording is plain. The page labels the tier that answered.

## Run it yourself

```bash
cd projects/investing-app-ai-explainer
pip install -e ".[dev]"
PYTHONPATH=src uvicorn investing_explainer.api:app --port 8030   # no model needed: template narrator
pytest -q && ruff check src tests
PYTHONPATH=src python -m investing_explainer.evaluate              # eval, writes eval-report.md
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn on the model narrator.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (stdlib). One container, non-root, `$PORT`, `GET /health`, in-memory state rebuilt on start. The same schema is plain SQL that ports to Postgres; SQLite keeps the demo free and self-contained.
- **Schema:** `users`, `bank_items` (provider status, last refresh, access token), `transactions` (kind-checked, integer cents, composite index on `(user_id, posted_on)`), `explanations` (status: active / rejected / superseded), `audit_log`.
- **Stale-sync detection:** `ledger.connections` compares last refresh with a fixed clock (2026-12-01) and a 24 h threshold, so a link the provider calls healthy but that has not refreshed is flagged. The clock is fixed so every run reproduces.
- **Grounding check (`explain.validate`):** every number must equal a computed figure (dollars, purchase count, year); advice words reject; at least two dollar figures must appear.
- **Guardrail (`guard.classify`):** ordered regex rules return `advice`, `answer` (with the figure key) or `out_of_scope`. Eval: 36 hand-written questions, per-class recall and precision in `eval-report.md`; 6 narrations pass, 5 planted bad narrations (invented figure, advice, prediction, no figures, wrong cents) are rejected. The set is written by the author, so it is a regression gate and not a claim about real customer phrasing.
- **Model path:** the model rewrites the template draft (small models copy numbers far more reliably when rewriting than when composing from a fact list; a composing prompt was tried first and the 1.5B model invented amounts, which the validator rejected). `llm.chat` posts to `$LLM_GATEWAY_URL/v1/chat/completions` with the visitor address, temperature 0, 75 s timeout, one retry on a queue-full 429, no retry on a per-visitor limit. The reply's `x_tier` and `x_label` are shown in the UI.
- **Dependency status:** `/api/deps` compares installed versions with `advisories.json`. The advisories are synthetic samples; the installed versions are real.
- **Boundary:** every route resolves the caller from a bearer token and filters by that user id; foreign ids return 404. Logging goes through `redact`, which removes bearer tokens and `access-sandbox-*` values. The demo tokens (`demo-ana`, `demo-ben`) are public sandbox values.
- **Not included:** no real bank or brokerage integration, no migrations tool, no payments. This is a slice, not a product.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
