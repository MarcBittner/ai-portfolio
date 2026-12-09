# Quarterly capacity and commitment planner

A director of engineering runs several teams on a SaaS product: a roadmap, work carried over from last quarter, escalations that eat capacity, new hires who are not productive yet, and a hiring budget. This page takes one quarter's numbers, lets a model propose the commitment, hiring, support reserve and planning buffer, and checks the plan against capacity, span of control and budget before anything is approved. All teams and numbers are invented.

Live: https://quarterly-capacity-commitment-planner.demo.tanglement.ai

## Try it (about three minutes)

1. Open the first case, an overcommitted roadmap with a 5% buffer and too little reserved for support. The page lists what breaks, in points.
2. Press "Ask the model" (or "Use the rule planner"). The proposal is shown with each check and the before and after capacity. The page says which one answered.
3. Press "Approve" on a passing proposal to get the quarter plan.
4. Press "Try a risky change by hand": commit 400 points, hire 20, no buffer. It is blocked and Approve returns an error.
5. Open the other cases: hiring ahead of the budget and the managers, escalations eating the roadmap, and a healthy plan.
6. Press "Run evaluation" for per-class scores of the offline paths.

## Run it

```bash
pip install -e ".[dev]"
uvicorn qplan.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn qplan.api:app   # with a model
python -m qplan.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- A plan is arithmetic: capacity after support and buffer against commitment plus carryover. The model proposes, the arithmetic accepts.
- A fix can only reduce risk: commitment and hires cannot go up, support and buffer cannot go down, and scope may not be cut by more than 40% to make the numbers work.
- Span of control, hiring rate and budget are checked together, because a hire that breaks one of them makes the quarter worse.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- **Rules** (`domain.py`): plannable capacity = (engineers + 0.25 x hires) x velocity x (1 - support) x (1 - buffer); commitment plus carryover must fit; buffer at least 15%; support at least the measured escalation share; at most 8 engineers per manager; hires within budget and at most 25% of engineers.
- **Change checks:** five one-way checks compare the proposal with the current plan.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
