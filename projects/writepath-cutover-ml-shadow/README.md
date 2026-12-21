# Write-path cutover and rule-to-model shadow

A small, working model of three jobs that come up when a platform with large live customers is rebuilt in place:

1. **Move a write path without disrupting customers.** Invoice writes go to the old monolith and the new service at once (dual write). Every record is compared. Traffic to the service rises in stages (shadow, 5%, 50%, 100%). If mismatches pass the limit at any stage, writes go back to the legacy path and the service stays in shadow. Try it clean, then with a rounding bug: the bug is caught at 5% traffic, and no customer sees an error.
2. **Replace a rule engine with a model, safely.** The rules keep deciding. A model scores the same invoices beside them. Four gates decide promotion: accuracy gain, input drift (population stability index), latency and cost. Run it on normal traffic and the model is promoted. Run it after a fuel-surcharge shift and the drift gate holds it back.
3. **Set one reference pattern for every squad.** Each service manifest is checked against a shared list: health endpoint, structured logs, SLO with alert, trace propagation, CI pipeline, canary deploy, contract tests.

All data is synthetic and seeded, so results repeat.

## Try it

1. Press **Cut over, clean service**, then **Cut over, service has a rounding bug**.
2. Press **Run on normal traffic**, then **Run after a fuel-surcharge shift**.
3. Press **Check the three squads**.

## Technical details

- Python 3.11, FastAPI, no other runtime dependencies. The model is a logistic regression trained in pure Python on 3,000 seeded invoices; drift is PSI per feature against the training sample.
- `src/cutover/sim.py` data, rules, model, PSI; `shadow.py` gates; `cutover.py` staged dual write; `standards.py` reference pattern; `api.py` routes.
- Endpoints: `GET /health`, `POST /api/cutover`, `POST /api/shadow`, `GET /api/standards`, `POST /api/standards/check`.
- The cutover is a simulation of the control logic (stages, reconciliation, rollback), not a database migration.
- Container: `Dockerfile`, port from `$PORT`. Tests: `pytest`; lint: `ruff check`.
