# Application adjudication API: taking over from an old system

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)

An office that decides applications has to leave its old system while that system is still taking
changes. This app moves the records across, shows what differs between old and new, decides each
application with written rules, and serves the results to other programs.

All applications and people in it are invented.

![The first screen with the five numbered steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/adjudication-api-legacy-migration/docs/main.webp)

## Try it

1. Start it as in Run it, open the page and press **Show legacy rows**. You see a total of 36 and the first 12 rows, with mixed date formats and name styles.
2. Press **Run sync**: 34 rows are inserted and 2 are quarantined. Press **Run sync again**: 34 are unchanged.
3. Press **Apply legacy writes**, then **Reconcile** under step 3. It lists four changed rows, two not yet migrated and one orphaned. Press **Sync** to insert the two and update the four.
4. Press **Adjudicate all**: 24 approved, 9 denied, 3 referred. Then press **Reconcile** under step 4.
5. Press **Compare v1 and v2**, then **Run contract check**. Six calls are each marked valid.

## What it does

| Part | What it does |
|---|---|
| Legacy system | Shows the old rows as the old system wrote them |
| Migrate | Copies them into typed tables and sets unreadable rows aside |
| Adjudicate | Applies four rules and stores the outcome with its reasons |
| Versioned contracts | Serves v1 (flat, marked deprecated) and v2 (structured, with the decision) |

A deny beats a refer. A passport that expires less than 183 days after filing, or a student
(`F1`) with no sponsor, is denied. A tourist (`B2`) stay over 180 days, or two or more earlier
denials, goes to an officer.

## Why it is built this way

- **A row that has not changed is left alone.** The sync compares a SHA-256 of the old row's fields with the one it stored. An unreadable row does not become an application, so it is tried again on each run.
- **Rows with an unreadable name or date are set aside with a reason.** Limit: an unknown status code is not set aside; it becomes pending.
- **The sync deletes no migrated application.** A migrated row purged in the old system is listed as orphaned for a person to review. Limit: **Reset the demo** clears both sides.
- **Deciding the same row twice adds no second decision.** A new one is stored when the synced record, the outcome, the reasons or the rule version differ. Limit: a change in the old system counts after a sync.
- **The contract check reads real responses.** After a sync it makes six calls and compares each body with a schema in the code. Limit: it checks types, required fields and allowed values, not date formats.

![The contract check marking each live v1 and v2 call as valid](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/adjudication-api-legacy-migration/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One HTML page] --> V[Django views]
  C[Other programs] --> V
  V --> S[Sync, reconcile, rules]
  S --> L[(Legacy rows)]
  S --> N[(Applications, decisions, quarantine)]
  V --> K[Schemas and contract check]
```

## Stack

| Layer | Choice |
|---|---|
| Web | Python 3.11 or newer, Django 5, gunicorn |
| Data | Django models in a database file; PostgreSQL when `DATABASE_URL` starts with `postgresql://` |
| Screen | One HTML page with a small script |
| Tests | pytest with pytest-django |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
DJANGO_SETTINGS_MODULE=adjudication_api.settings gunicorn adjudication_api.wsgi:application --bind 0.0.0.0:8080   # http://localhost:8080
```

For PostgreSQL, install the `postgres` extra and set `DATABASE_URL` to its address.

## Technical details

- **Data:** 36 generated applications. The old system is a table inside this app, not a second server.
- **Saved state:** the database file is in the temp folder (or `ADJ_SQLITE`) and survives a restart. **Reset the demo** starts over.
- **Access:** there is no sign-in. Anyone who can reach the app can sync, adjudicate and reset.
- **API:** `/api/v2/applications` pages by cursor, up to 50 a page. In v2, an unused whole-number id and a page setting that is not a number return the same error shape. The v1 list and detail calls send `Deprecation`, `Sunset` and a link to v2.
- **Schemas:** `/api/v1/openapi.json` and `/api/v2/openapi.json`.
- **Tests:** they cover migration, the rules and the schemas. `ci.sh` runs them against PostgreSQL.
- **Not included:** user accounts, a real old system, and tests with many writers at once.
