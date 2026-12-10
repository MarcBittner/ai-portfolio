# money-app-engineering-scorecard

For the person who leads engineering at a consumer banking and borrowing app. One page answers four questions: which teams are delivering reliably, whether the customer number each team owns is moving, what breaks when the audience grows, and whether a change that moves money may ship.

**Live:** https://money-app-engineering-scorecard.demo.tanglement.ai. All teams, numbers and code are synthetic.

![The teams view](docs/screenshot.png)

## Try it (about 3 minutes)

1. **Teams and outcomes.** One team has spent its error budget (stabilize), one takes twelve days to ship (unblock delivery). Press **3x users**: a healthy team now runs out of capacity.
2. **Money-moving release gate.** MM-101 retries a transfer without an idempotency key: blocked. MM-102 adds the key: it now needs an engineer and a risk approver. Tick Dana, who wrote it, and the approval is refused. Tick Sam and Ivy to clear it.
3. Pick **MM-104**. The rules pass, but the eligibility check is wrong. Press **Ask the model to read the diff**.
4. Pick **MM-105**. The code is fine; it is blocked because its team has no error budget left.
5. **Weekly note to the CTO.** Press **Draft**.

## Why it is built this way

- A delivery metric alone does not say whether customers are better off, so each team's row carries the one customer number it owns.
- Where money moves, the rules are exact, so code owns them: integer cents, an idempotency key, a feature flag, a test, two approvals, and a feature freeze when the error budget is gone. No approval overrides a block.
- A model is useful for what rules cannot see and for wording. Its findings must point at a line the change added, and they only add caution. Its note is thrown away if it contains a number the code did not compute. If no model answers, the page says so.

## Technical details

Python 3.11, FastAPI, one static page. No database. Sample diffs are Kotlin.

```bash
pip install -e '.[dev]'
pytest -q
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn money_scorecard.api:app --port 8080
```

`LLM_GATEWAY_URL` takes any OpenAI-style endpoint; set `LLM_MODEL` if it needs a model name.

| File | Role |
|---|---|
| `teams.py` | team data, scorecard calls, the code-written note |
| `gate.py` | sample changes, release rules, approvals |
| `llm.py` | gateway client and the checks on model output |
| `api.py` | HTTP endpoints |

Limits: the rules are pattern checks over short sample diffs, not a Kotlin parser; approvals are not authenticated or stored.
