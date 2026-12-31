# Hosted upgrade waves

Plans how one release of a learning platform reaches many hosted customer sites. All sites, teams, numbers and rules are made up.

Live: https://hosted-upgrade-waves.demo.tanglement.ai

- Puts every site on a night and a local window, Monday to Thursday, after a canary and a day of soak.
- Gives each window to a team in its working day (Wellington, London, Denver) and counts the out-of-hours minutes against home teams only.
- Leaves out sites on a PostgreSQL version that is too old, skips exam weeks, and puts customised sites last.
- Health gate: error rate, p95 page time and cron backlog; a breach holds later waves and lists rollback steps.
- Writes a GitHub Actions matrix or an Argo CD ApplicationSet for a wave, as text. It runs nothing.

Python 3.11, FastAPI, no database: each answer is computed from the request.

```
pip install -e '.[dev]' && pytest && ruff check .
uvicorn waves.api:app --port 8080
```
