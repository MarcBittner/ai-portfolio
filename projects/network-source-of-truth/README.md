# Network Source of Truth

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://network-source-of-truth-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-FF4438?logo=redis&logoColor=white)](https://redis.io/)

Network teams run automation from their inventory. If the inventory puts two devices in one rack
space, or gives one address to two hosts, the automation acts on wrong data. This inventory
refuses those entries, logs device and address changes, and passes them on to other systems.

**Live demo: [network-source-of-truth-demo.tanglement.dev](https://network-source-of-truth-demo.tanglement.dev)**

The sites, racks, devices and addresses are invented.

![A rack view, with a server refused because its space is taken](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-source-of-truth/docs/main.webp)

## Try it

1. Press **Place a server on an occupied unit**. With the seeded data it is refused, and the message names the device in the way. Press **Place a server in free space**, and the new server appears in the rack while there is room.
2. Press **Allocate next free IP**, then **Fail the next delivery, then allocate**. The delivery table shows the second message arriving after two attempts.
3. Press **Compare ORM queries**. The same 50 devices take 201 database queries in a simple loop and 1 in the tuned version.
4. Press **Run utilisation report in the background**. A worker builds the report and the page shows the fullest prefixes.
5. Press **Check SQL**. The two sample statements are flagged, because they would block writes on a large table.

## What it does

- **Data model and business rules** shows a rack and places servers in it.
- **APIs and integrations** hands out addresses and lists the signed messages that follow.
- **Fast as data grows** times queries with and without tuning, and with and without an index.
- **Custom objects plugin** adds a new object type with its own table while the app runs.
- **Release safety: migration check** looks for database changes that would block writes or break running code.

## Why it is built this way

- **Device and address writes share one set of rules.** The API calls `services.py` to place and move devices and to allocate addresses. That file also has a rule for cables, but no API call uses it yet. The seed data and code that saves a model directly skip the service checks, so a new feature has to call a service too.
- **Two callers do not get the same space.** Placing a device locks its rack, and allocating an address locks its prefix. Eight requests for one rack space at once gave one success and seven refusals. For rack space, this holds only for writes that use the service.
- **Messages are queued after the change is saved.** A refused change sends none. The gap is on the other side: if Redis is down at that moment, the change is saved, the caller gets an error, and the message stays queued with no job to send it.
- **Speed is measured on the spot.** The page runs both versions and shows the counts, times and query plans. The times depend on the machine. The planner chooses the index, and here it can pick the unique index on addresses, not the GiST one named on the page.

![The delivery table and the query comparison](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-source-of-truth/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> D[Django REST API]
  D --> S[Rules in one service layer]
  S --> P[(PostgreSQL)]
  S -->|after commit| Q[Redis queue]
  Q --> W[RQ worker]
  W -->|signed message| R[Built-in receiver]
  W -->|report| P
  D --> C[Custom objects plugin] --> P
  D -->|report jobs| Q
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, Django 5, Django REST Framework, Gunicorn |
| Data | PostgreSQL with `inet` and `cidr` types |
| Jobs | RQ on Redis |
| Page | One Django template with its script inside |
| Tests | pytest with pytest-django |

## Run it

Needs Python 3.11 or newer, PostgreSQL and Redis. The database user must be allowed to create databases, because the tests make their own. Run from this folder and put your own addresses in the first two lines.

```bash
export DATABASE_URL=postgres://app@127.0.0.1:5432/app
export REDIS_URL=redis://127.0.0.1:6379/0
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
python manage.py migrate
python manage.py seed
python manage.py worker &
gunicorn sot.wsgi:application --bind 127.0.0.1:8080 --threads 4
```

Then open http://localhost:8080. The tests empty the Redis database in places and can leave jobs in it, so do not point them at one you need.

## Technical details

- **Seed data:** 4 sites, 40 racks, 280 devices and over 60,000 addresses.
- **Messages:** each carries an HMAC signature, and the receiver does not accept a wrong one. A failed delivery gets up to three more tries. By default the receiver is part of the app, and `RECEIVER_URL` can point elsewhere.
- **Signing secret:** a sample value is used unless you set `WEBHOOK_SECRET`.
- **Migration check:** it matches five text patterns. It misses other risks, such as adding a required column.
- **Custom objects:** limits of 10 types and 100 records per type, which requests arriving at once can pass. A type cannot be changed later.
- **Privacy:** there is no sign-in, and the names and records you enter are visible to other visitors.
- **Tests:** rack rules, simultaneous allocation, jobs, query counts, the plugin and the shipped index migration.
- **Not included:** user accounts and permissions. The reasons behind the design are in `docs/decisions.md`.
