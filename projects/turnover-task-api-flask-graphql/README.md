# turnover-task-api-flask-graphql

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![React task board over the REST API, with the SQL statement count of each request](docs/screenshot.png)

A task service for short-term-rental property operations: turnover cleans, inspections, repairs, restocks and guest requests across a portfolio of properties. One Flask and SQLAlchemy data layer is served two ways, as a REST API and as a GraphQL API, with a React task board on top and a language-model step that turns a free-text message into a typed task.

**Live demo:** https://turnover-task-api-flask-graphql-demo.tanglement.ai · synthetic properties, crews and tasks.

## Try it in three minutes

1. **Task board (REST).** Filter by status and change a task's status. The line under the filter shows the request and how many SQL statements it cost: one, with property and assignee joined in.
2. **Same data (GraphQL).** Run the narrow query, the nested query and the property tree. The resolver joins related rows only when the query selects them, so a query that asks for more does not add a statement per row.
3. **Triage a message.** Pick an example or type one ("the hot tub is not heating"). A language model suggests the type, priority and title; the reply is checked against the same allowed values the database uses, and keyword rules take over if the model is down or answers badly. The label shows which one answered. Create the task, then see it on the board.

## Why it is built this way

- **One service layer, two interfaces.** REST routes and GraphQL resolvers call the same functions, so validation and rules live once. A test asserts both interfaces return the same data.
- **Performance is visible.** Every response carries `X-DB-Queries`; tests pin the statement count for list, nested and tree queries so a lazy-loading regression fails the build.
- **AI is bounded.** The model suggests; code validates. A malformed or out-of-range reply never reaches the database, and the fallback is labelled rather than hidden.

## Run it locally

```bash
cd projects/turnover-task-api-flask-graphql
pip install -e ".[dev]"
PYTHONPATH=src flask --app "turnover_api.app:create_app()" run --port 8080
pytest -q
ruff check src tests
```

## Technical details

- **Stack:** Python 3.11, Flask 3, SQLAlchemy 2 (typed declarative models), graphql-core (schema-first SDL), React 18 (vendored UMD build, no build step), SQLite in memory, gunicorn, `pytest`, `ruff`. Container: non-root user, `$PORT`, `GET /health`, 128 MB guidance in `oracle.conf`.
- **Data model:** `properties`, `assignees`, `tasks` (foreign keys to both, composite index on `(status, priority)`). Synthetic seed of 6 properties, 5 assignees and 30 tasks, rebuilt on start.
- **REST:** `GET /api/tasks` (status, property_id, limit up to 200, offset), `POST /api/tasks`, `PATCH /api/tasks/{id}`, `GET /api/properties`, `GET /api/assignees`, `GET /api/summary`, `POST /api/triage`. Invalid input returns 422 with a message.
- **GraphQL:** `POST /graphql` with `summary`, `tasks(status, propertyId, limit, offset)`, `properties` and the `updateTaskStatus` mutation. Queries are validated against the schema before execution.
- **Eager loading:** `joinedload` for many-to-one, `selectinload` for the property-to-tasks tree; the GraphQL `tasks` resolver inspects the selection set and joins only what is selected.
- **Model step:** calls a shared chat gateway with a 20 s timeout and a 600 character input cap; output is parsed from the first JSON object and validated. Tests inject the caller, so no test touches the network.
- **Limits:** no authentication, no migrations (schema created at start), state resets on restart, single worker process.
