# Moving travel applications off an old system while it still runs

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://travel-application-adjudication-migration.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)

An agency replacing an old system has to move applications across while the old one keeps
taking changes. This app copies them over, decides each one with written rules and offers two
versions of an API for other teams.

**Live demo: [travel-application-adjudication-migration.demo.tanglement.ai](https://travel-application-adjudication-migration.demo.tanglement.ai)**

All applicants and applications are invented.

![The migration step with two unreadable rows held aside](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/travel-application-adjudication-migration/docs/main.webp)

## Try it

1. Press **Show legacy rows**, then **Run sync**. 34 applications move across and 2 are quarantined. **Run sync again** leaves 34 unchanged.
2. Press **Apply legacy writes**, then **Reconcile**. You see changed rows, new filings and one row the old system deleted.
3. Press **Sync**, then **Reconcile**. The changes and new filings are in. The deleted one is still listed as orphaned.
4. Press **Adjudicate all**, then the **Reconcile** beside it. The parity block counts agreements with the old system and lists the disagreements.
5. Press **Compare v1 and v2**, then **Run contract check**.

## What it does

| Part | What it does |
|---|---|
| Legacy rows | Shows the first rows as the old system wrote them |
| Migrate | Copies rows into typed columns and records a fingerprint of each source row |
| Reconcile | Lists new rows, migrated rows that changed or disappeared and quarantined rows, and compares decisions |
| Adjudicate | Stores an outcome with its reasons and a rule version |
| Versioned contracts | The same application through v1 and v2, checked against the published schemas |

The data is one shared set, so other visitors' presses change it.

## Why it is built this way

- **A repeat sync skips migrated rows that have not changed.** Each application keeps a SHA-256 of its source fields. The match is on the old system's id.
- **A row that fails to parse is set aside.** A name or date the code cannot read goes to quarantine with the reason. Some odd values still parse, and other kinds of bad value are not caught this way.
- **The sync does not delete applications.** A migrated row removed from the old system shows as orphaned for a person to review. Reconcile can still report in sync while orphans remain.
- **Decisions come from rules.** A passport that expires less than 183 days after filing, or a student with no sponsor, is denied. A tourist stay over 180 days, or two earlier denials, goes to an officer. A deny wins.
- **Deciding twice in a row adds nothing.** If the latest decision matches, it is returned. A decision is marked stale while the application differs from the source row it was made on.

![Parity between new and old decisions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/travel-application-adjudication-migration/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  O[Legacy table] --> S[Sync]
  S --> A[(Applications)]
  S --> Q[(Quarantine)]
  A --> R[Rules] --> D[(Decisions)]
  A --> V[API v1 and v2]
  B[Browser page] --> V
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, Django 5 without a REST framework |
| Server | Gunicorn |
| Data | A file database by default, PostgreSQL through `DATABASE_URL` |
| Page | One HTML file with its script inline |
| Tests | pytest with pytest-django |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
export DJANGO_SETTINGS_MODULE=travel_adjudication.settings
gunicorn travel_adjudication.wsgi:application --bind 0.0.0.0:8080
```

## Technical details

- **PostgreSQL:** install the `postgres` extra and set `DATABASE_URL`.
- **v1:** flat fields, marked with `Deprecation`, `Sunset` and `Link` headers.
- **v2:** a nested applicant, the decision, cursor paging and a status filter. An unknown id such as 9999 and a limit that is not a number get the same error shape.
- **Contract check:** a small validator looks at types, required fields and allowed values. It does not check date formats or extra fields.
- **Parity:** only applications the old system had approved or denied are compared.
- **Tests:** migration, quarantine, reconcile, rules, both API versions and the validator.
- **Not included:** sign-in, a real old system or a real agency. The legacy system is a table in the same database.
