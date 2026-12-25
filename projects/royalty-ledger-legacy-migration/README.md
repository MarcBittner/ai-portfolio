# Royalty ledger: legacy migration and allocation

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://royalty-ledger-legacy-migration.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)

A service takes over from an old royalty system. It moves the usage reports across while
the old system keeps writing, splits revenue among rights owners to the cent, and serves
statements through two API versions.

**Live demo: [royalty-ledger-legacy-migration.demo.tanglement.ai](https://royalty-ledger-legacy-migration.demo.tanglement.ai)**

All data, revenue figures and ownership shares are invented.

![The first steps of the migration walk-through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/royalty-ledger-legacy-migration/docs/main.webp)

## Try it

1. Press **Reset the demo**, then **Show legacy rows**. There are 60 rows with mixed formats.
2. Press **Run sync**, then **Run sync again**. The first run inserts 58 and quarantines two unreadable rows. The second reports 58 unchanged.
3. Press **Apply legacy writes**, **Reconcile** and **Sync**. Reconcile names four changed rows, two new ones and one orphan.
4. Press **Allocate all periods**, **Allocate again**, then **Parity with legacy**. The second allocation creates no new run.
5. Press **50,000 rows**, then **Compare v1 and v2** and **Run contract check**.

## What it does

| Step on the page | What it shows |
|---|---|
| The legacy system | The first 12 exported rows and the total |
| Migrate into the relational model | Insert, update, unchanged and quarantine counts |
| The old system keeps changing | Differences between the two systems, then a sync |
| Allocate and compare with the old payouts | Paid, held and escrow amounts, and each owner against the old payouts |
| The same rules at volume | The split run on synthetic rows, with its time |
| Versioned contracts | One statement line in both versions and a check of the replies |

## Why it is built this way

- **The sync compares checksums.** A checksum covers the id, service, period, recording code, plays and old payout. The limit: a migrated row that is later purged from the old system stays in the new one.
- **Split money is rounded by largest remainder.** A run is rejected if paid, held and escrow do not add up to the pool. The limit: a row that breaks after it was migrated is quarantined but still paid on its old values.
- **Stale statements are marked.** Usage, ownership and the rule version are hashed, and version 2 marks a statement stale once those inputs change. The limit: an owner under $1.00 is marked held, and nothing carries it to a later period.
- **The old API stays while the new one is used.** A version 1 statement GET sends deprecation and sunset headers, and version 2 returns structured amounts with cursor paging. The limit: there is no sign-in, so any visitor can sync or reset.

![The parity and contract results after the walk-through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/royalty-ledger-legacy-migration/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> V[Django views]
  V --> S[Sync, reconcile, allocate]
  L[Legacy rows] --> S
  S --> D[(Database)]
  V --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, Django, gunicorn |
| Database | `django.db.backends.sqlite3` by default, PostgreSQL by `DATABASE_URL` |
| Page | One static HTML file with its own script |
| Tests | pytest and pytest-django |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
export DJANGO_SETTINGS_MODULE=royalty_ledger.settings
gunicorn royalty_ledger.wsgi:application --bind 0.0.0.0:8080
```

Then open http://localhost:8080.

## Technical details

- **Pools:** webcast, simulcast and background each have a fixed revenue, split by plays and then by ownership share in a month where the service has plays. A recording with no registered owner goes to escrow.
- **Parity:** the old payouts used the first owner of a recording and rounded row by row, so the differences are not from rounding alone.
- **Contract check:** after an allocation, six replies are checked against the schema definitions with a small validator in `contracts.py`.
- **API:** `/api/v1/statements` and `/api/v2/statements`, each with an `openapi.json`.
- **PostgreSQL:** install the `postgres` extra and set `DATABASE_URL`. It was not tested for this page.
- **Terraform:** `infra/main.tf` is a sketch of a cloud layout and has not been applied.
