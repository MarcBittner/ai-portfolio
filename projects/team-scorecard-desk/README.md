# team-scorecard-desk

An engineering manager's week for one team, on one page. Which services are healthy, whether a change written by a coding agent may merge, and what really fits in the quarter.

## What it shows

- **Scorecards.** Six services graded Bronze, Silver or Gold by rules in code. The team owns one number: services at Silver or better.
- **Review of AI-written changes.** Pattern checks run first, then a model reads the diff as a second reviewer. The model can add caution but never clear a finding. A person decides, and overriding the gate takes a written reason that is logged.
- **An honest quarter plan.** Capacity is people times weeks, minus leave, minus the time pages actually took. The page shows when the product ask does not fit and what a counter-proposal does to the team's number.

## Try it (about 3 minutes)

1. On **Scorecards**, click `webhook-relay`: no owner, no runbook, most of the night pages.
2. On **Review an AI change**, keep PR-412 (a retry around a card charge) and press *Review this change*. The pattern checks see nothing wrong with it; read what the model says, then judge it yourself. Pick PR-421 and review: string-built SQL is sent back. Try to approve it without a reason.
3. On **Quarter plan**, look at the product ask (over capacity), switch to the counter-proposal, then have the model draft the note.
4. On **Eval**, see which planted bugs the rules catch and which they miss.

## Why it is built this way

Agents make writing code cheap, so review and operations become the limit. Anything that decides something (grade, gate, capacity) is plain tested code. The model reads and words, and what it returns is checked: findings must point at a line the change added, and numbers in the drafted note must match the computed plan. If no model answers, the page says so, shows the code-only result, and asks for a person instead of clearing the change.

## Technical details

Python 3.11, FastAPI, one static page. No database; the data is synthetic and decisions live in memory until restart.

```bash
pip install -e '.[dev]'
pytest -q
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn scorecard_desk.api:app --port 8080
```

`LLM_GATEWAY_URL` takes any OpenAI-style endpoint; set `LLM_MODEL` if it needs a model name (a local Ollama does).

| File | Role |
|---|---|
| `catalog.py` | services and Scorecard rules |
| `changes.py` | ten sample changes with labelled defects |
| `gate.py` | pattern checks and the merge gate |
| `llm.py` | gateway client and the checks on model output |
| `plan.py` | capacity, plan items, the code-written note |
| `evalrun.py` | rules scored per defect class |

Limits:

- The pattern checks are a few regular expressions, written alongside the samples. The eval is a regression gate, not an accuracy claim.
- The note check verifies numbers and item ids and a plain "it fits" contradiction. It does not verify every sentence.
- The model is a small one on a shared gateway. It can miss bugs and invent them, which is why its findings only ever ask for a person.
- There is no sign-in; the audit log is a demonstration, not a record.
