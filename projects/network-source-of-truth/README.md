# Network source of truth

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A record of what is in a network and where: sites, racks, devices, cables, prefixes and addresses. It is built on Django and PostgreSQL, with a REST API, background jobs and a plugin that adds new object types while the app is running.

**Live demo:** https://network-source-of-truth-demo.tanglement.dev

The demo runs on a small server that sleeps when idle, so the first visit can take a minute. All data is made up.

## The problem

Network teams automate from their inventory. If it accepts two devices in one rack unit or hands one address to two hosts, the automation acts on wrong data. As the inventory grows, list pages and lookups slow down, and long work has to move off the request.

## Try it

1. Place a server on an occupied rack unit and read the refusal, then place one in free space.
2. Allocate an address and watch the signed webhook get delivered. Fail the next delivery and watch it retry.
3. Compare the naive and tuned ORM queries, then the query plans with and without the index.
4. Run the utilisation report as a background job.
5. Create a custom object type and add a record to its new table.
6. Paste migration SQL and see which statements would block writes.

## Technical details

- Django 5 and Django REST Framework; PostgreSQL (`inet`, `cidr`, GiST, advisory locks, row locks); RQ on Redis with retries and a scheduler; gunicorn.
- `src/dcim/`: models, rules (`services.py`), jobs, performance measurements, migration check. `src/customobjects/`: the plugin.
- [Design decisions](docs/decisions.md) records each architectural choice and its cost.
- The demo container runs PostgreSQL, Redis, one worker and the web server together, with the database seeded when the image is built. A real deployment would run them apart.
- There is no authentication: it is a public demo with made-up data. Webhooks only go to the built-in receiver.

Run it:

```
docker build -t source-of-truth . && docker run -p 8080:8080 source-of-truth
```

Test it (needs PostgreSQL and Redis in `DATABASE_URL` and `REDIS_URL`):

```
pip install -e '.[dev]' && ruff check src tests && pytest -q
```
