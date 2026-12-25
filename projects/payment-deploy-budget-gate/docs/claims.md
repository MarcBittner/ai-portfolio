# Claims

- "The model does not set the verdict." | src/deploygate/investigate.py:64 | live: model said processor degraded, the rules verdict stayed bad release
- "Release notes and summaries are checked for new digits." | src/deploygate/deploys.py:104 | read team_note; live note was labelled numbers checked
- "Actions pass a fixed gate." | src/deploygate/gate.py:17 | live: failover blocked, rollback allowed
- "A rollback needs the rules to blame a release without an irreversible migration, and a replay is refused if failed requests lack an idempotency key." | src/deploygate/gate.py:17 | read check; eval blocks unsafe actions
- "Five sample releases, the budget used, four guardrails and the verdict." | src/deploygate/deploys.py:33 | live: five release buttons
- "Alerts: burn rates of 14.4x over an hour and 5 minutes, 6x over 6 hours and 30 minutes, and 1x over 3 days and 6 hours." | src/deploygate/slo.py:28 | read POLICIES
- "Privacy: incident sessions live in memory, up to 200." | src/deploygate/api.py:18 | read
- "Guardrails: budget not spent (a reliability fix is allowed through), little budget left needs a staged rollout and a way back, and an irreversible change may not roll out in place." | src/deploygate/deploys.py:59 | live: the four guardrails

## Not run

- `pip install -e ".[dev]"`, `uvicorn` as printed: dependencies installed with uv; pytest, eval and the CLI ran with PYTHONPATH=src.

## Pictures

pending

## Unsure

none
