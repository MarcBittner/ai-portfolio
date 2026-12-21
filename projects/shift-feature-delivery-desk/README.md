# shift-feature-delivery-desk

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-API%20%2B%20page-009688.svg) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)

**Live:** https://shift-feature-delivery-desk-demo.tanglement.ai

How a feature on an hourly-shift marketplace goes from a user's complaint to a call on whether it worked. A request from workers, businesses, support or leadership is cut to the smallest version that solves it, then run through gates for design, build and rollout, and after launch the numbers decide: keep it, iterate or roll it back. The same gates run over every project in flight so the team can see what is blocked and why. Requests, projects and figures are invented.

## Try it (about three minutes)

1. Pick **Workers want to see what a shift paid** in section 1. The metric, its target and a guardrail that must not worsen are shown.
2. Press **Scope version 1** with the 8-day budget. The cash-out button, the payout endpoint it depends on and the earnings summary go in; the prediction model and the chart are deferred, each with its reason. Drop the budget to 3 and the page says the essential pieces do not fit rather than silently cutting them.
3. In section 3 press **Move to next stage** straight away. It is blocked: no owner, design not reviewed, no rollback plan. Fill those in and it moves to build.
4. Press it again: the version 1 pieces are not built, tests are not passing and there is no feature flag. Tick them and it moves to deliver.
5. In section 4 enter a metric of 32 and a guardrail of 2 and press **Make the call**: widen the rollout. A guardrail of 9 rolls it back whatever the metric says.
6. Section 5 shows three projects in flight with what blocks each one.

## Why it is built this way

- **Scope is rules, not a guess.** Pieces the request cannot work without come first, dependencies come with them, and spare budget goes by value per day.
- **Gates make practice visible.** Owner, reviewed design, rollback, flag and tests are checked by code, so skipping one is a blocked button instead of a meeting.
- **A metric and a guardrail are chosen before build**, so the call after launch is made on numbers agreed in advance.
- **State lives in the browser.** The server only checks; nothing is stored.

## Run it locally

```bash
cd projects/shift-feature-delivery-desk
pip install -e ".[dev]"
uvicorn shiftdesk.api:app --port 8080
pytest -q
```

## Technical details

| Piece | File |
|---|---|
| Request data, success metrics and guardrails, board seed | `src/shiftdesk/data.py` |
| Smallest-version scoping with dependencies and budget | `src/shiftdesk/scope.py` |
| Stage gates, rollout decision, board | `src/shiftdesk/lifecycle.py` |
| API and single page (vanilla JS) | `src/shiftdesk/api.py`, `src/shiftdesk/static/index.html` |

Limits: four invented requests; the rollout decision uses one metric and one guardrail; the stack is Python and FastAPI with a plain-JS page.
