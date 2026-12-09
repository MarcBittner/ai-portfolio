# app-database-quota-control-plane

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

SQL database as a service for third-party developers. A developer describes an app in plain words, a language model drafts the tables, and the platform hands back an isolated database in seconds. The hard part of running this for thousands of strangers' apps is that one of them will misbehave, so every app gets a storage quota, a time limit per query, a row limit and a request rate, and none of them can see another's data.

**Live:** https://app-database-quota-control-plane.demo.tanglement.ai. All apps and data are invented and reset when the service restarts.

## Try it in three minutes

1. Press **Create database**. A model writes the schema; the page says which model answered, or that a built-in template was used.
2. Click a table name next to **Run** to read its sample rows.
3. Under **Be a bad neighbour**, run all four: an endless query is stopped at the time limit, filling the disk ends at the quota with reads still working, opening another app's database is refused, and a burst of 60 requests gets 429s. After each one the other app is queried to show it was not affected.
4. Fill the disk, then press **pro**. The same app can write again.

## Why it is built this way

- **Limits live in the database engine.** The service never tries to decide whether a statement is safe by reading its text. The engine's authorizer allows a short list of operations, so an unusual spelling of a forbidden one is still forbidden.
- **The model proposes, the sandbox decides.** Its SQL is first built in a throwaway database under the same limits. Only table and index statements are kept. If it does not build, a template is used and the page says so.
- **A full database stays readable.** Hitting the quota rolls back that one write and nothing else.

## Technical details

Python, FastAPI and SQLite, one container.

| Limit | How it is enforced |
|---|---|
| Storage | `max_page_count` set from the plan |
| Time per query | SQLite progress handler that interrupts at a deadline |
| Rows returned | the cursor is read only up to the plan's limit |
| Isolation | one database per app; authorizer allow list; attached databases limited to 0 |
| Memory | 100 KB per value, process-wide heap cap |
| Request rate | token bucket per app, answered with 429 and `Retry-After` |

What a production version would change: databases on a distributed SQL cluster rather than in process memory, token buckets in Redis so every API node shares them, and the control plane run as a Kubernetes operator that places and moves app databases.

Code: `src/appdb/engine.py` (limits), `control.py` (provisioning and drills), `llm.py` (schema drafting), `api.py`.

```
pip install -e '.[dev]'
pytest -q
uvicorn appdb.api:app --app-dir src --port 8080
```
