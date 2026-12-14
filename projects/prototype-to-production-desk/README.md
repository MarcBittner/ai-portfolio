# prototype-to-production-desk

Staff and program teams build prototypes faster than an organisation can run them. This desk shows a technology leader which prototypes may become supported services, which datasets are trustworthy enough for self-service analytics, and whether the support team can carry the result.

**Live:** https://prototype-to-production-desk.demo.tanglement.ai (synthetic data; nothing here is real)

## What it shows

- **Prototypes.** Seven prototypes built by program, research, operations and business-development staff, with users, staff hours saved and support hours needed. A prototype is ready only with a named service owner, a runbook, monitoring, a security review if it touches sensitive data, and certified datasets underneath. Every gap is listed in plain words.
- **Data trust.** Seven datasets from different systems. A dataset is certified for self-service analytics only with a named steward, a refresh within 7 days, at least 95% completeness and one agreed definition across systems. "Participants" fails because two systems count it differently.
- **Promotion plan.** Pick what goes to production this quarter against 12 hours a week of support capacity. Code blocks a plan that includes a prototype that is not ready and one that exceeds capacity. A model drafts the note to the executive team, and code rejects it if it uses a number or prototype that is not in the plan.

## Try it (about 3 minutes)

1. Open **Prototypes** and click `P7 Learner outcomes explorer`: it has an owner, runbook, monitoring and a security review, yet it is held back because it reads two datasets that are not certified.
2. Open **Data trust**: `Learner outcomes` has no steward and is 30 days stale; `Participants` has a conflicting definition.
3. Open **Promotion plan**. The proposed plan promotes `P1` and `P4`: 90 staff hours a week freed for 9 support hours.
4. Press **Program leads' ask**: adding `P7` is blocked on data, and the support load is over capacity.
5. Press **Draft the note** and read the label under it: it says whether a model or the code wrote the text, and whether the checks passed.

## Why it is built this way

Moving from scattered tools and manual work to a platform means more than shipping prototypes: each one needs an owner, a way to run and watch it, and data people can trust. Here those are plain rules anyone can read; the model only words what the rules decided, and a person owns the call.

## Technical details

- Python 3.11, FastAPI, one static page. Data is synthetic and in memory.
- `catalog.py` holds the prototypes, datasets and the readiness and certification rules. `plan.py` computes hours saved, support load and blockers. `llm.py` calls the shared gateway and checks the reply: every number must be one the plan computed, every prototype id must exist, a blocked plan must say it is blocked.
- If the gateway is missing, busy, or answers from its offline tier, the page shows the code-written note and says so.
- Endpoints: `GET /health`, `GET /api/prototypes`, `GET /api/datasets`, `GET/POST /api/plan`.
- Tests: `pytest -q`; lint: `ruff check src tests`. Container listens on `$PORT`.
- Not covered: real prototype or dataset inventories, authentication, or a real approval workflow.
