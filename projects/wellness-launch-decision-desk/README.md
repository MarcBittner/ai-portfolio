# wellness-launch-decision-desk

A consumer wellness and game app has more feature ideas than a small engineering team can ship. This desk shows how one product engineer turns an idea into a launch decision: read the A/B experiment, check the guardrails and the user feedback, apply the team's launch checklist, then roll out in stages behind a flag.

**Live:** https://wellness-launch-decision-desk-demo.tanglement.ai (synthetic data; nothing here is real)

## What it shows

- **Ideation to launch decision.** Four features (streak freeze, friend cheers, a thought-reframe exercise, a pet outfit shop), each with control and variant results for the primary metric, opt-outs and user feedback.
- **Data-informed, with judgment.** A feature ships only with a significant lift, enough users in each arm, opt-outs under the guardrail and feedback that agrees. Friend cheers lifts return rate but doubles opt-outs, so it is held.
- **Team norms as code.** A five-item launch checklist (flag, kill switch, events, accessibility, rollback) gates the rollout. Untick an item and the rollout turns into "blocked" with the reason.

## Try it (about 3 minutes)

1. Open `F1 Daily check-in streak freeze`: it ships, all checklist items are done, and the rollout runs 1%, 10%, 50%, 100% with a gate at each step.
2. Untick `Rollback plan written and rehearsed`: the verdict stays ship, but the rollout is blocked.
3. Open `F2 Friend cheer notifications`: lift is positive and significant, yet opt-outs rose over the guardrail, so the verdict is hold.
4. Open `F3`: only 1,480 users saw the variant, under the 2,000 minimum, and the lift is not yet significant, so it iterates.
5. Open `F4`: no real lift and an accessibility review is missing.

## Why it is built this way

A small team moves fast by making the call rules explicit: the same thresholds apply to every idea, a person can see why, and the checklist lives next to the data instead of in someone's head.

## Technical details

- Python 3.11, FastAPI, one static page; data is synthetic and in memory.
- `decide.py` runs a two-proportion z-test (standard library only) and the ship / iterate / hold rules; `catalog.py` holds experiments, thresholds and the checklist.
- Endpoints: `GET /health`, `GET /api/features`, `GET /api/features/{id}`, `POST /api/features/{id}/checklist/{key}` (what-if, stateless).
- Tests: `pytest -q`; lint: `ruff check src tests`. Container listens on `$PORT`.
- Not covered: a mobile client (Flutter), real event pipelines, sequential testing or multiple-comparison correction.
