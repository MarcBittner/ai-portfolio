# Turnover Task Service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://turnover-task-api-flask-graphql-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Between two guests, a rental home has to be cleaned, inspected, fixed and restocked. This
app keeps those tasks for a group of properties, shows what each request costs the
database, and turns a typed message such as "the hot tub is not heating" into a proper task.

**Live demo: [turnover-task-api-flask-graphql-demo.tanglement.ai](https://turnover-task-api-flask-graphql-demo.tanglement.ai)**

All properties, crews and tasks are invented.

![The task board, with the number of SQL statements the request used](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/turnover-task-api-flask-graphql/docs/main.webp)

## Try it

1. On **1 Task board (REST)**, set the **Status** filter to **open**. The table shows up to 12 tasks. The line above it shows the request and that it ran one SQL statement.
2. Change the status of a task in the last column. The totals above the table move with it.
3. Open **2 Same data (GraphQL)**, pick **Property tree** and press **Run query**. The answer nests tasks inside each property and cost 2 SQL statements.
4. Open **3 Triage a message**, press **Suggest a task** and read the type, priority and title. The line "Answered by" says whether a model or the keyword rules replied.
5. Press **Create the task**. The page shows the new task number, and the open total on the first tab goes up by one. The table stops at 12 rows, so the new task is not in it.

## Screens

| Screen | What it does |
|---|---|
| Task board (REST) | Tasks with property, assignee, priority and status, filtered by status |
| Same data (GraphQL) | Three ready queries and a box to write your own, with the statement count |
| Triage a message | Four examples or your own text, a suggested task, and a button to create it |

## How the AI is kept honest

- **The model suggests and a person creates.** A suggestion is only shown. It becomes a task when someone presses the button. This holds for the page: a program that calls the API can create tasks directly.
- **A reply outside the allowed values is dropped.** The type and priority must be on the same lists the task service uses, and the title must not be empty. Keyword rules answer instead. The check covers the form and not the judgement: a wrong but allowed type gets through.
- **The page says who answered.** The label names the model, or the keyword rules and why they stepped in. The rules cover refused calls, timeouts and bad JSON. A gateway reply with no message in it is not handled and ends in an error.
- **The cost of a request is visible.** The server counts SQL statements and returns the number in the `X-DB-Queries` header. It counts statements and says nothing about how long they took.
- **Related rows are joined when a query names them.** The GraphQL task list reads the selected fields and joins property and assignee in one statement. A query that names them inside a fragment misses the join and costs more statements.

![A suggested task with the label that says who answered](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/turnover-task-api-flask-graphql/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|REST| R[Flask routes]
  B -->|GraphQL| Q[GraphQL resolvers]
  R --> S[service.py: rules and queries]
  Q --> S
  S -->|SQLAlchemy| D[(SQLite)]
  R -->|message text| T[triage.py: check the reply]
  T --> M[Model gateway]
  T --> K[Keyword rules]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, Flask, `gunicorn` in the container |
| Data | SQLAlchemy models on SQLite |
| GraphQL | `graphql-core`, with the schema written as text |
| Page | JavaScript with no build step |
| AI | A chat model behind a gateway, called with the standard library |
| Tests | `pytest`, and `ruff` for style |

## Run it

Needs Python 3.11 or newer. The page works without a model: the keyword rules answer.

```bash
cd projects/turnover-task-api-flask-graphql
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
flask --app "turnover_api.app:create_app()" run --port 8080
```

Then open http://localhost:8080.

## Technical details

- **REST:** `GET /api/tasks` takes `status`, `property_id`, `limit` (200 at most) and `offset`. `POST /api/tasks` creates and `PATCH /api/tasks/{id}` changes status, priority or assignee. A value that is not allowed gets a 422 and a message.
- **GraphQL:** `POST /graphql` reads tasks, properties and totals. Its one mutation, `updateTaskStatus`, calls the same function as the REST route. Creating a task is REST only. A query with a syntax error returns a plain server error.
- **Model call:** set `LLM_GATEWAY_URL` to use your own gateway. The message is cut to 600 characters and the wait is 20 seconds. The text you type in triage is sent to that gateway.
- **Data:** 6 properties, 5 assignees and 30 tasks, loaded when the database is empty. With the commands above the database is in memory and a restart resets it. Set `TURNOVER_DB` to keep it in a file, as the container does.
- **Tests:** they pin the statement count for the task list, the nested query and the property tree, and compare the task status seen through both interfaces. A stand-in replaces the model.
- **Page library:** a copy of React 18 stored in the project.
- **Not included:** sign-in (visitors share one task list), schema migrations, and paging on the board.
