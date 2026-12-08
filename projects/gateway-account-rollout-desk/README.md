# gateway-account-rollout-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![the account list ranked by churn risk, with the rollout checklist for the top account](docs/screenshot.png)

The working view of someone who owns the top accounts on an AI gateway proxy. It ranks the accounts by churn risk, shows exactly why each one scores the way it does, checks the customer's proxy config against a rollout checklist, ties their support tickets to the config gap that causes them, and drafts the update to send. The recurring gaps across accounts go to a roadmap list.

**Live:** https://gateway-account-rollout-desk.demo.tanglement.ai. All accounts, configs, usage and tickets are invented. The config uses LiteLLM-style keys; the `teams` and `account` blocks are an export snapshot this demo defines.

## Try it in three minutes

1. **Accounts.** Six accounts ranked by risk. Press **Open Summit Health** (the top one).
2. **Account review.** The score is a sum of named signals with evidence: usage down 45 percent, 10 percent of requests failing, one of three teams active, a blocking config finding, a ticket open four days, renewal in 38 days. The checklist lists the fixes in order, each with the snippet to apply. A hard-coded provider key comes first.
3. Under **Tickets and root cause**, "429 for the whole team at 9am" is tied to the missing shared rate limits across three replicas and the missing team limits: fix the config, do not raise the limit. "We keep getting rejected after lunch" has no keyword; a model places it as a rate limit and must quote the words it relied on. The page says which model tier answered.
4. Press **Draft customer update**. A model writes three sentences from the computed facts; if it states a number that is not in them, the template text is shown instead and the label says so.
5. Open **Ridge Logistics**: "All calls from the routing team just stopped working" is placed as a budget problem and the checklist opens with the exhausted budget. Edit the config in the box (change the team's `spend`) and press **Re-check** to watch the score move.
6. **Roadmap gaps** counts the failed checks across accounts and lists feature asks from tickets. **Eval** shows rules-only accuracy against the seeded labels, including the two tickets the rules miss.

## Why it is built this way

- The score, the tiers and the checklist are code. A model reads tickets and phrases the update; it never sets a score.
- A model-assigned ticket theme counts only if its quote is found in the ticket. A drafted update is kept only if every number in it is in the computed facts.
- Root cause over patch: a rate-limit ticket points at the config check that explains it, not at raising the limit.
- Everything is visible: each risk signal has its evidence, each failed check says what it saw.
- The page works with no model. The tests and the eval never call one.

## Run it

```bash
cd projects/gateway-account-rollout-desk
pip install -e ".[dev]"
ruff check src tests && pytest -q
PORT=8080 uvicorn gar.api:app --app-dir src   # set LLM_GATEWAY_URL to enable the model path
```

## Technical details

- Python 3.11, FastAPI, one static page, PyYAML. `GET /health` for the host; 256 MB container; state-free.
- `checks.py`: ten checks over the config (master key and provider keys from the environment, database, team budgets and limits, fallbacks, retries and timeout, shared limits across replicas, guardrails, spend logging). Blockers: master key, database, provider keys.
- `health.py`: risk signals (usage drop, error rate, budget exhausted, no spend ceiling, low adoption, config blockers, config gaps, slow ticket, renewal soon). Watch at 25, at risk at 50, capped at 100. Ticket rules per theme plus the theme-to-check map used for root causes.
- `llm.py`: shared OpenAI-compatible gateway client. Ticket classification max 50 tokens and at most two model calls per review; update max 90 tokens. Offline, 429, bad JSON, missing quote and ungrounded numbers all fall back to rule or template text with the reason in the label.
- `account.py`: review, checklist, portfolio and roadmap. `evaluate.py`: six labelled accounts and nine labelled tickets.
- Endpoints: `GET /api/portfolio`, `POST /api/account`, `POST /api/update`, `GET /api/roadmap`, `GET /api/eval`.
