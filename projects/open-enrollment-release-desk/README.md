# Open enrollment release desk

A Medicare broker platform has to be ready before open enrollment, and that date does not move. Three squads share six engineers, and a high pen test finding, a platform migration and an AI broker assistant all compete for the weeks left before code freeze. This desk shows what will not make it, a model proposes what to move, and code enforces the lines before a director approves. All squads, work and numbers are invented.

Live: https://open-enrollment-release-desk.demo.tanglement.ai

## Try it (about three minutes)

1. The page opens on **Pen test finding lands 10 weeks out**: the core platform squad cannot fit the security fix, the migration and the audit trail before the freeze.
2. Click **Ask the model**. The label names the model and tier. A plan that breaks a rule is blocked with the reasons and retried once. If no model answers, the rule planner does and says so.
3. Click **Use the rule planner**, then **Approve**: you get a plain-language update for leadership saying what ships, what waits and how much room each squad has.
4. Click **Try skipping the security fix**: refused.
5. Open **Assistant fails its eval**: the AI assistant is held back until it passes.
6. Click **Run evaluation**.

## What it enforces

- A high security finding is never deferred past open enrollment.
- Work already promised to brokers for the season holds.
- The AI assistant ships only if it passes at least 95% of its eval cases.
- At most one engineer changes squads, and no squad is left empty.
- Every squad's work fits the weeks left.

## Run it

```bash
pip install -e ".[dev]"
uvicorn enrollment_desk.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn enrollment_desk.api:app   # with a model
python -m enrollment_desk.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: squad capacity and load, the eval gate, the five checks, a rule planner that searches every allowed combination for the least deferred work, and the leadership update.
- Capacity is engineers x weeks x 0.75. This is a planning model, not a scheduler, and the eval pass rate is an input to it.
- `kit.py`: the propose, verify, retry loop (two attempts, the second gets the rejection reasons), strict JSON parsing and the gateway client. Model calls go through a shared gateway (`LLM_GATEWAY_URL`).
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
