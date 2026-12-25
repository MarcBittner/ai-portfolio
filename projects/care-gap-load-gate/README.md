# A gate for nightly claim files

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-gap-load-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

Doctors' practices phone patients who are due for a test or a visit, working from a list built
out of nightly health plan claim files. A broken file means staff call people who already had
the test. This app checks each file first and keeps the current list when a new file fails a check.

**Live demo: [care-gap-load-gate-demo.tanglement.dev](https://care-gap-load-gate-demo.tanglement.dev)**

All practices, patients and claims are invented.

![The load screen with a held claim file and recent loads](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-gap-load-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**. The top card reads "Care lists are current".
2. Choose **Lab renamed its A1c code** and press **Run the load**. The file is held, and the page says how many patients would have stayed on the call list for a test the file shows they may have had.
3. Press the button to map HBA1C-POC to the A1c test and replay. The same file is published, with no code change.
4. Press **Back to all loads**, choose **File cut off part way**, press **Run the load**, then **Reject file and request a resend**.
5. Go back and press **Compare rebuilds**. It reports 0 rows differ and the time of each rebuild.

## Screens

| Screen | What it does |
|---|---|
| Care list load gate | Alert or all-clear, file picker, recent loads, call counts by practice, audit notes and reset |
| Load | Status, the checks for a file run in the demo, and for a held file the suggested next step |
| Practice | The first 40 open items for one practice |
| Compare rebuilds | Full rebuild against a rebuild of 300 patients, with differences and times |

## Why it is built this way

- **A new file is merged on trial.** It is merged and the affected lists are rebuilt inside a database transaction, then rolled back if any check fails. The limit: added claims do not lengthen a list, so the check on list rises does not trip and the checks on the file's rows do the work. Mapping a code rebuilds the lists before the replay is checked, and that rebuild stays.
- **A claim key is counted once.** The merge skips a key it already has, so the sample normal file sent twice adds no rows. The limit: a resend with new keys counts as new.
- **A nightly load rebuilds the patients who gained rows.** A button and a test compare a rebuild of 300 patients with a full one. The limit: that shows agreement for the data tested, not a proof.
- **Held files come with a suggested kind of fix.** The page names a setting, a resend or a code change. The limit: the suggestions are written for the sample failures.

![A held file with its checks and the suggested fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-gap-load-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Claim file] --> S[Staged rows]
  S --> M[Merge and rebuild in a transaction]
  M --> C{Checks pass}
  C -->|yes| P[Published lists]
  C -->|no| H[Rolled back and held]
  H -->|map code and replay| M
```

## Stack

| Layer | Choice |
|---|---|
| Web | Django 5 with server-rendered templates, gunicorn |
| Database | PostgreSQL 15 in the Docker image, with nightly files staged by `COPY` through psycopg |
| Tests | pytest with pytest-django |

## Run it

Needs Python 3.11 or newer and a running PostgreSQL server. The example logs in as a superuser.

```bash
cd projects/care-gap-load-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/postgres
pytest -q
python -m caregap      # create tables and sample data
gunicorn caregap.wsgi:application --bind 127.0.0.1:8080
```

## Technical details

- **Checks:** at least 70% of a typical night's rows, at most 2% unmapped codes, at most 1% unknown patients, no reversed rows, and no list rising more than 3%.
- **Data:** 6,000 patients, about 141,000 claim rows and fourteen nights of load history. The lists are worked out as of 22 December 2026.
- **One writer:** a database advisory lock lets one load or reset run at a time.
- **Shared copy:** visitors share one database, and **Reset sample data** restores it for all. There is no sign-in.
- **Endpoints:** `/health` checks the database. `/metrics` gives counts of stored loads by status and open items by measure.
- **Docker:** the image carries its own PostgreSQL, or uses `DATABASE_URL`. `docker build -t care-gap-load-gate .` then `docker run -p 8080:8080 care-gap-load-gate`.
- **Not included:** a scheduler, real claim file formats, a rule for reversed claims, and replaying a file that was set aside with a ticket.
- **Tests:** file types, unchanged lists after a held or repeated file, replay, rebuild match, reset, page actions and CSRF.
