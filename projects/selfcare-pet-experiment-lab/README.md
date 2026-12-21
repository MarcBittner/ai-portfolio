# selfcare-pet-experiment-lab

A small backend and screen for a self-care app built around a virtual pet: players do short self-care quests (check in, breathe, write a gratitude line) to keep the pet well. The hard part for the product team is deciding what to build and what to ship. This lab shows that loop end to end: rank ideas, find the cheapest way to de-risk each, run an A/B test, and end with a written ship, hold or stop call.

**Live:** https://selfcare-pet-experiment-lab-demo.tanglement.ai (all data is made up, with a fixed random seed).

## Try it in three minutes

1. **Idea backlog.** Six ideas ranked by impact x confidence / effort, each with the cheapest de-risk step (a fake-door button, a paper prototype, a 2% flag).
2. **Experiments.** Drag *Users per arm*. *Reminder tone* reads **Keep running** while underpowered and turns into **Ship** once it has enough users. *Daily quests: 3 vs 5* **Stops** because the opt-out guardrail gets worse. *Mood card* is **Held** because its launch checklist is open. *Open on breathing* is **Dropped**: enough users, no lift.
3. **Assign a user.** The same user id always gets the same variant, and each experiment splits users independently.
4. **Play a quest.** Send the same event twice: the pet gains energy once.

## Why it is built this way

- **A call, not a chart.** The decision rule is written in code: stop if the guardrail is significantly worse, hold if the launch checklist is open, keep running until the planned sample size, ship only above the minimum lift and p < 0.05.
- **Stable assignment without a database.** The variant comes from a hash of experiment and user, so any service gets the same answer and a flag can be rolled back without a release.
- **Clean, versioned API.** `/api/v1/...`, validated input, idempotent event ingest, OpenAPI at `/docs`.
- **Team norms as a checklist.** An experiment is not ready without a hypothesis, guardrail, sample size, rollback flag, owner and a second reviewer on the analytics events.

## Run it

```bash
cd projects/selfcare-pet-experiment-lab
pip install -e ".[dev]"
pytest -q
uvicorn pet_lab.api:app --port 8080
```

## Technical details

Python 3.11, FastAPI, pydantic v2. Two-proportion z-test with a normal approximation; required sample size from the usual 80% power, 5% significance formula. Readouts are simulated from a seeded generator per experiment, so every reload gives the same numbers. State (pets, seen event ids) is in memory and resets on restart.
