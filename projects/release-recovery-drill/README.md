# Release recovery drill

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-recovery-drill-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Putting the old program back after a bad release does not put the data back. This demo deploys a
sample release, lets you try to recover it and shows what is still broken.

**Live demo: [release-recovery-drill-demo.tanglement.dev](https://release-recovery-drill-demo.tanglement.dev)**

All data is invented.

![A rename release rolled back, with two failing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-recovery-drill/docs/main.webp)

## Try it

1. Press **2.2 Rename owner to team**. The verdict reads "helm rollback is NOT enough".
2. Press **Deploy release**, then **Roll back app**. Two checks fail: reading workflow runs and handling queued jobs.
3. Press **Restore database snapshot**. Runs 101, 102 and 103 are now lost, and search still points at them.
4. Press **Replay accepted writes**, then **Rebuild job queue**. All 5 checks pass.
5. Press **2.2 Add team beside owner**, then **Deploy release** and **Roll back app**. This version of the change rolls back with all checks passing.

## What it does

| Part | What it does |
|---|---|
| Pick a release | Four sample releases, each with its migration, a verdict and commands |
| Deploy, then recover | Deploy, roll back, restore, replay, and rebuild the queue or index |
| Is the platform recovered? | Five checks on the database, queue and search index |
| Workflow runs the serving version can read | The rows the running version can see |

## Why it is built this way

- **The verdict comes from the migration file.** Statements are matched against a few patterns for adding, filling, renaming and dropping. The limit: these are narrow text matches and can judge a change wrongly.
- **An unmatched statement is marked unsafe.** The limit: comments and semicolons are handled crudely, so quoted text can mislead the check.
- **The queue and search index are not in the snapshot.** After a restore alone, they still hold the newer runs. The limit: both are held in memory.
- **The `--atomic` flag is added to the command only for a safe verdict.** Otherwise the advice is to fix forward or restore and replay. The limit: the commands are printed, not run.

![The platform recovered after restore, replay and a rebuilt queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-recovery-drill/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|release and actions| A[FastAPI app]
  A --> P[Fresh platform per drill]
  P --> D[SQLite database and snapshot]
  P --> Q[Job queue and search index in memory]
  A --> V[Migration verdict]
  V --> F[Sample migration files]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Database | SQLite in memory, standing in for a server database |
| Page | One HTML file with its own script |
| Deploy files | A Helm chart, Terraform and a GitLab pipeline, as samples |
| AI | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/release-recovery-drill
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m recoverdrill.gate deploy/releases/2.1-add-priority.sql
uvicorn recoverdrill.app:app --port 8043   # open http://127.0.0.1:8043
```

## Technical details

- **State:** the page sends your list of actions and the server replays it on a new database, so visitors do not share data.
- **Snapshot:** taken with the SQLite backup function before the migration file is applied.
- **Order:** an action before the deploy is refused. So is a replay before the old version is back.
- **Gate:** the command above exits 0 for a compatible file and 1 for a file it judges unsafe.
- **Tests:** they compare the verdict with the drill for each sample release.
- **Not included:** a real cluster, recovery timing and sign-in. The files in `deploy/` are not run by this demo, apart from the migrations.
