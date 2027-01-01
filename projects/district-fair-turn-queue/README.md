# One district opens its places: do other families wait?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://district-fair-turn-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5.2](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![GraphQL](https://img.shields.io/badge/GraphQL-Graphene-E10098?logo=graphql&logoColor=white)](https://docs.graphene-python.org/)
[![Celery](https://img.shields.io/badge/Celery-5-37814A?logo=celery&logoColor=white)](https://docs.celeryq.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

Many school districts can share one enrollment system. When one opens its places, hundreds of families apply at once.
This demo runs that morning for real and counts how long families in the other 11 districts wait.

**Live demo: [district-fair-turn-queue.demo.tanglement.ai](https://district-fair-turn-queue.demo.tanglement.ai)**

All districts, families and pupils are made up.

![Both answers side by side, with the waiting jobs of each district](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/district-fair-turn-queue/docs/screenshot.png)

## Try it

1. Keep **A fair turn for each district** and press **Open places in the biggest district**. In about 20 seconds the answer starts with "No".
2. Choose **One line for everybody** and press the button again. The same rush gives "Yes", beside the first.
3. Open **8 ways in, 8 refused**. Each try shows both results.
4. Read the audit below and press **Save the audit as a file**.

## Who runs it this way

- [AWS Builders' Library on fairness](https://aws.amazon.com/builders-library/fairness-in-multi-tenant-systems/): each customer of a shared system gets the experience of having it alone, and unplanned load is turned away.
- [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): owners pass the rules unless forced, and unique and foreign key checks always do.
- [AWS database blog](https://aws.amazon.com/blogs/database/multi-tenant-data-isolation-with-postgresql-row-level-security/): the customer is a runtime setting, and the application owns no tables.
- [Celery on prefetching](https://docs.celeryq.dev/en/stable/userguide/optimizing.html): with long tasks, a worker should reserve one at a time.

All read on December 31, 2026.

## What it does

| Part | What it does |
|---|---|
| Switch and button | One rush from a fixed seed |
| Answer and picture | Waiting jobs by district, and the third worker |
| Counts | Sent, stored, lost, double, "busy" |
| 8 ways in | Tries on another district's pupils |
| Audit | Five findings with proof, hours and AWS cost |
| Clear my results | Removes your own runs |

## Why it is built this way

- **Turns are real Celery queues.** One queue per district, taken in turn by Kombu's round robin, with a prefetch limit of 1. A test shows that a limit of 8 breaks the fairness.
- **The database holds the wall.** Row security is forced on each district table. The application signs in as a role that owns nothing, and sets the district inside one transaction.
- **Every refusal has a control.** Each of the eight tries also runs on a copy without protection, where it must get through.
- **Nothing is lost when told to wait.** A district over 20 requests a second gets HTTP 429 with Retry-After. The sender tries again, and a unique key stores each application once.
- **The limit came first.** Under fair turns no other district may wait over 2.0 seconds. Five runs gave 0.3 to 0.4 seconds. With one line, five runs gave 4.4 to 4.7.

![The eight tries, each refused with protection and getting through without it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/district-fair-turn-queue/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[Django and Graphene]
  C[Conductor: sends the rush] --> W
  W --> D[(PostgreSQL with row security)]
  W --> R[(Redis: queues, shares, cache)]
  R --> K[Celery workers: 2, then 3]
  K --> D
  S[Supervisor] -. starts the third on job age .-> K
```

## Stack

| Layer | Choice |
|---|---|
| Web | Python 3.11, Django 5.2, graphene-django, Gunicorn |
| Jobs | Celery 5 on Redis, threads pool, one job at a time |
| Data | PostgreSQL 15, psycopg |
| Page | Plain HTML, CSS, JavaScript and SVG |
| Cloud, not applied | Terraform for ECS Fargate in `infra/` |
| Tests | pytest on real services, ruff |

## Run it

Needs Python 3.11, PostgreSQL 15+ and Redis, and an empty database with an administrator account.

```bash
cd projects/district-fair-turn-queue
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/app
export REDIS_URL=redis://127.0.0.1:6379/0
pytest
python -m fairturn.supervisor   # http://localhost:8080
```

Or the container, with its own database and Redis: `docker build -t fairturn . && docker run -p 8080:8080 --cpus 1 --memory 512m fairturn`.

## Technical details

- **Measured:** on an ARM server, container limited to one CPU and 512 MB, memory in use peaked at 420 MB. Fair turns gave 0.6 to 1.2 seconds, one line 5.7 to 5.8.
- **Limits:** it needs one full CPU. At 0.75 the first run after a start took 2.4 seconds under fair turns, over the limit. Rushes run one at a time.
- **Price of fairness:** in these runs the big district finished about a second later under fair turns.
- **Privacy:** no sign-in and no typed text. Runs are removed after an hour.
- **Made up:** the 0.15 second wait in place of a text service, the busy hours and extra workers in the bill.
- **Bill:** Fargate compute only, from AWS's public price list, linked on the page.
- **Assumption:** districts may share one database.
- **Left out:** a login, real messages, schema migrations and an AWS deployment.
- **Main choice:** one database with row security. A database per district isolates more and costs more to run.
- **At ten times the size:** more workers and web tasks, a connection pooler that keeps transaction settings, and queues grouped by size.
- **Real data:** it would sit in the chosen US AWS region. [FERPA rules](https://studentprivacy.ed.gov/ferpa) (34 CFR 99.31) require reasonable methods so officials see only records they have a legitimate educational interest in.
