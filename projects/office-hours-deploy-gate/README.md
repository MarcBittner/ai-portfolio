# office-hours-deploy-gate

![release gate](docs/screenshot.png)

A dental office cannot stop seeing patients because a deploy went wrong. This is a release path for the Spring Boot services behind its schedule, charts and insurance claims: engineers, and AI agents working for them, can ship without waiting on anyone and without being able to hurt much.

**Live:** https://office-hours-deploy-gate.demo.tanglement.ai. All services, practices and metrics are synthetic; nothing touches a cluster.

## Try it in three minutes

1. **D-101**, a new column and a screen change. Press **Ship it**. Checks pass and traffic moves 5%, 25%, 50%, 100%.
2. **D-103**, an agent's change that breaks. Ship it at 10 AM: it is rolled back at the first step. Reload, set the release time to 5 AM and ship it again: no open office ever saw it.
3. Press **Ask the model what happened**.
4. **D-102**, a column rename. It is blocked: old and new code run side by side during a release, and a plain index build would lock the appointment table. Press **Apply the suggested fix**, then ship.
5. **D-104**, a bigger connection pool. Blocked, because pool size times pods would run the database out of connections mid-rollout.
6. **D-106**, an agent asking to file insurance claims. Fix the double-filing risk, press **Approve** as the agent (refused), then type your own name.
7. Open **Check your own migration and application.properties** and paste yours.

## Why it is built this way

- **Closed offices go first.** A bad version should be found while no patient is in a chair.
- **Self-service is the default.** A person is asked only when a change wants new access, so the question is rare enough to be read.
- **Checks explain themselves.** Every failed check says what to change.
- **Compare with the old version, not a fixed line.** If both are failing, the clearinghouse is down and rolling back would not help.
- **Code decides, the model explains.** The model's explanation is shown only if the log lines back it; otherwise a rule-written one is shown and labelled.

## Technical details

- The gate is Python 3.11 and FastAPI with one static page. The services it guards are modelled as Java 21 / Spring Boot; no JVM runs here.
- `engine.py`: eight checks read from the Flyway SQL and `application.properties` (pattern matching, not a SQL parser), the approval rule, office hours by time zone, and the rollout. Limits per step: error rate more than 1 point above the old version, p95 latency more than 1.3 times, or more than 2 pod restarts.
- The GitHub Actions workflow and Kubernetes deployment shown on the page are generated text, not applied.
- State is in memory per browser session.
- Model calls go through a shared gateway (`LLM_GATEWAY_URL`); without it the page still works.

```bash
cd projects/office-hours-deploy-gate
pip install -e '.[dev]'
uvicorn deploygate_hours.api:app --app-dir src --port 8080
pytest -q && ruff check src tests
```
