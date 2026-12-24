# Shared database surge check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-database-surge-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Postgres 16](https://img.shields.io/badge/Postgres-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A hosting team runs many customer sites on one shared database server. One customer has a big
deadline and asks for more web servers. If the team says yes without counting, the other
customers' sites can lose their database. This app counts first, then tries it on a real database.

**Live demo: [shared-database-surge-check-demo.tanglement.dev](https://shared-database-surge-check-demo.tanglement.dev)**

All customers, files and loads are invented.

![The request to grow one site to 12 pods, held because seven other sites could be refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-database-surge-check/docs/screenshot.png)

## Try it

1. Read the answer. It says **HOLD**: `northbay-hospitals` asks for 12 pods, which can take 302 connections. The other sites need 157, and the server can give 395.
2. Press **Rehearse the peak on a real database**. In about ten seconds a small PostgreSQL fills up. You see pages refused on neighbour sites, and the lines the server logged.
3. Under **Ways out**, press **Route through PgBouncer**. The connections now fit, but the answer is still **HOLD**: two cron runners can run the same task. Rehearse again to see broken locks and failed exports.
4. Press **Fix config.php**. The answer turns to **GO**. Rehearse once more: no neighbour is refused, and each cron task runs once.
5. Press **Reset sample data** and set **Learners online** to 5000. The advice changes to **Allow fewer pods**, because eight pods are now enough.

## What it does

| Part | What it shows |
|---|---|
| **The request** | The site, the pods it asks for and the expected load |
| The answer | Go or hold, the connections against the limit, and the count site by site |
| **The rehearsal** | Pages served and refused, cron tasks run twice, locks left behind |
| **Ways out** | Three changes, what each one costs, and the answer after it |
| **The change to merge** | A patch over the files, to copy or save |
| **Check your own files** | Paste or pick your own four files |

## Why it is built this way

- **The files are the source.** Pods, workers, pools and limits are read from Kubernetes YAML, Terraform, `pgbouncer.ini` and `config.php`. Load is typed in, because no file holds it.
- **A release counts too.** Kubernetes starts extra pods while a new version rolls out, so 12 pods can be 15. PgBouncer pools count once per PgBouncer pod.
- **A pooler is not a free fix.** In transaction mode it breaks locks and cursors that need one database session. The check reads the site's settings and holds until they change. It knows the settings of one PHP learning platform layout.
- **The rehearsal is counted, not computed.** It starts PostgreSQL and PgBouncer, opens connections and records what they answer. It is scaled down, so a plan very close to the limit may pass a run. The page then says that the run did not show what the check predicts.

![The rehearsal after the pooler alone: neighbours are safe, but tasks run twice and exports fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-database-surge-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, holds the files] -->|check, apply| A[FastAPI]
  A --> R[Readers: YAML, Terraform, INI, PHP]
  R --> C[Connection count and rules]
  C --> O[Ways out and patch]
  B -->|rehearse| L[Throwaway lab, one at a time]
  L --> P[PgBouncer]
  L --> D[(PostgreSQL 16)]
  P --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Readers | PyYAML, `python-hcl2`, and small readers for the INI and PHP files |
| Rehearsal | PostgreSQL 16, PgBouncer 1.26, `psycopg` |
| Screen | HTML, CSS and JavaScript, no build step |
| Tests | pytest, with the rehearsal run inside the image |

## Run it

Needs Docker.

```bash
cd projects/shared-database-surge-check
docker build -t surge-check .
docker run --rm --memory 256m -p 8080:8080 surge-check
```

Open http://localhost:8080. To run the tests with the real databases:

```bash
docker build --target test -t surge-check-test .
docker run --rm surge-check-test
```

## Technical details

- **Privacy:** pasted files stay in the browser tab and go to the server only to be answered. The lab gets numbers, site names and settings, in a folder that is deleted after the run.
- **The rule:** hold when this site at its largest, with a release rolling out, plus the other sites at their smallest size, need more than `max_connections` minus the reserved ones. All sites peaking together is shown as a note.
- **Rules of thumb:** 70% busy workers, 10 MB plus one `work_mem` per connection, 90% of the instance memory. They are constants in `budget.py`.
- **Limits:** one database server per check, `aws_db_instance` only, literal values instead of Terraform variables. CPU and disk are not checked. Each file can be up to 200 kB.
- **Visitors:** rehearsals take turns. When four are waiting or running, the next one is asked to come back.
- **Not included:** sign-in, reading a live cluster, applying the change.
