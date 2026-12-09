# platform-rationalization-desk

A technology leader's platform portfolio on one page: which enterprise platforms (CRM, ERP, HR, web, data, integration) meet their reliability targets, who must approve an AI-written change on each, and what retiring the overlapping ones really saves and costs.

## What it shows

- **Portfolio scorecard.** Nine synthetic platforms held to 99.9% availability, a change failure rate of 15% or less, and vendor support that does not end within a year. Every miss is listed in plain words.
- **AI change policy.** A platform that meets its targets needs one human approver for an AI-written change. One that misses them needs two. A platform already over the failure target with a large share of AI-written changes is frozen to human-only changes.
- **Retirement plan.** Pick platforms to retire. Code works out the yearly saving, the integrations to re-point, the migration cost against a budget, and blocks plans that leave a business area with no platform. A model drafts the note to the executive team, and code rejects it if it uses a number or platform that is not in the plan.

## Try it (about 3 minutes)

1. Open **Portfolio** and click `CRM-B`: it misses availability, change failure and support dates.
2. Open **AI change policy**: `WEB-A` is frozen for AI changes, `CRM-A` needs one approver.
3. Open **Retirement plan**. The proposed plan retires three platforms and fits the budget.
4. Press **Finance's ask**: adding `ERP-1` is blocked because it is the only ERP.
5. Press **Draft the note** and read the label under it: it says whether a model or the code wrote the text, and whether the checks passed.

## Why it is built this way

Leaders are asked to move fast with AI and keep control. Here the decisions are plain rules anyone can read; the model only words what the rules decided, and a person owns the call.

## Technical details

- Python 3.11, FastAPI, one static page. Data is synthetic and in memory.
- `catalog.py` holds the portfolio, targets, scorecards and the approver policy. `plan.py` computes savings, migration cost (45k per integration, 1.5 engineer-weeks each) and blockers. `llm.py` calls the shared gateway and checks the reply: every number must be one the plan computed, every platform id must exist, a blocked plan must say it is blocked.
- If the gateway is missing, busy, or answers from its offline tier, the page shows the code-written note and says so.
- Endpoints: `GET /health`, `GET /api/portfolio`, `GET/POST /api/plan`.
- Tests: `pytest -q`; lint: `ruff check src tests`. Container listens on `$PORT`.
- Not covered: real platform data, authentication, or a real approval workflow.
