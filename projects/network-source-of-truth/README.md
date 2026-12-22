# network-source-of-truth

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://network-source-of-truth-demo.tanglement.dev

![rack view refusing a clashing server](docs/screenshot.png)

Network teams automate from their inventory. If it accepts two devices in one rack space, or gives one address to two hosts, the automation acts on wrong data. This demo is an inventory that refuses those, records each change, and stays quick as it grows. All data is invented.

The demo sleeps when idle, so the first visit can take a minute.

## Try it
1. Press **Place a server on an occupied unit**: it is refused. Press **Place a server in free space**: it appears in the rack.
2. Press **Allocate next free IP**, then **Fail the next delivery, then allocate**. The change log shows the signed webhook delivered on the second attempt.
3. Press **Compare ORM queries**: 201 database queries become 1. Press **Compare query plans** to see the same lookup with and without an index.
4. Press **Run utilisation report in the background**, then **Create a "circuit" type and add a record**, which makes a new table while the app runs.
5. Press **Check SQL**. It names the statements in the sample migration that would block writes.

## Why it is built this way
- Rules live in one service layer that the API, the seed and the jobs share, so a new entry point cannot skip them.
- Rack placement locks the rack row, and address allocation takes a lock per prefix, so two callers cannot get the same space.
- Changes are recorded explicitly and webhooks are queued after commit, so nothing is sent for a change that was rolled back.
- More decisions and their costs are in [docs/decisions.md](docs/decisions.md).

## Technical details
- Django 5, Django REST Framework, PostgreSQL (`inet`, `cidr`, GiST), RQ on Redis.
- `src/dcim/` (models, rules, jobs, measurements), `src/customobjects/` (the plugin that adds object types).
- The container runs the database, Redis, one worker and the web server together. A real deployment would run them apart.
- Tests (pytest, needs PostgreSQL and Redis) cover the rules, jobs, performance measurements and the plugin.
- Not included: sign-in. Webhooks only go to a built-in receiver.

```sh
docker build -t network-source-of-truth . && docker run -p 8080:8080 network-source-of-truth
```
