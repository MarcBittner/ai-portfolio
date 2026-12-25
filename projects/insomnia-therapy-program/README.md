# A six-week digital program for long-term insomnia

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://insomnia-therapy-program-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776ab)
![Django](https://img.shields.io/badge/framework-Django-092e20)
![PostgreSQL](https://img.shields.io/badge/database-PostgreSQL-4169e1)

People who sleep badly for months can be helped by a structured therapy that changes when and how they go to bed. This demo gives a patient a sleep diary, lessons and weekly check-ins, and gives the care team and a paying health plan a view of the results.

**Live demo: [insomnia-therapy-program-demo.tanglement.dev](https://insomnia-therapy-program-demo.tanglement.dev)**

All patients and partners are invented, and nothing here is medical advice.

![The patient screen with tonight's sleep window](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/insomnia-therapy-program/docs/main.webp)

## Try it

1. Press **Reset sample data**. The first sample patient is in week 3, and **Tonight** says to be in bed at 00:00 and up at 06:30.
2. Under **Sleep diary**, set **Hours in bed last night** to 5 and **Hours asleep** to 9, then press **Save night**. It is refused.
3. Set them to 6.5 and 5, tick **Simulate a flaky connection (send twice)** and press **Save night**. It is sent twice and saved once.
4. Press **Mark lesson done**, then **Fill example answers** and **Submit check-in**. The program moves to week 4 and the sleep window shrinks by 15 minutes.

## What it does

| Tab | What it does |
|---|---|
| Patient session | Tonight's bedtime, the week's lesson, the sleep diary, the check-in and the severity score by week. |
| Outcomes | Summary figures, a report by partner with a CSV download, and the care team list with follow-up flags. |
| Access health | The share of requests that did not fail, against a target, with refused entries listed apart. |

**Known fault:** in a current Chromium (version 159), pressing **Outcomes** or **Access health** shows an application error page. The cause is one line in `web/app/page.tsx`.

## Why it is built this way

- **Fixed rules set the sleep window and scores.** They sit in one file that a clinician can read, and no model is used. The limit: the window stays put with fewer than 5 nights logged in the last 7.
- **An immediate retry is saved once.** Each diary entry and check-in carries a request key. The limit: a later save for the same day replaces the night, and resending the older request then overwrites it again.
- **Small partner groups are withheld.** A partner with fewer than 5 measured patients shows no results. The limit: the care team list on the same site names each sample patient, and there is no sign-in.
- **Refused entries are counted apart from failures.** A night that cannot be true is marked as refused. The limit: the log covers GraphQL requests sent by POST, and misses ones over 64 KB.

![A diary entry sent twice and saved once](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/insomnia-therapy-program/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Next.js page] -- GraphQL --> D[Django app]
  D --> R[Program rules]
  D --> P[(PostgreSQL)]
  D --> L[Request log]
  L --> P
  D --> C[Partner report CSV]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, Django 5, Strawberry GraphQL |
| Database | PostgreSQL through the Django ORM |
| Page | TypeScript, React, Next.js exported as static files and served by Django |
| Tests | pytest, Vitest, ruff |

## Run it

Needs Python 3.11 or newer, Node 22 and a PostgreSQL server. Set the address of an empty database, then run from this folder:

```bash
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/app
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
cd web && npm ci && npm run build && npm test && cd ..
python -m ruff check src tests && pytest -q
python -m sleepprogram
```

Open port 8080.

## Technical details

- **Sleep window:** it is kept between 5 and a half and 9 hours. Before week 6, a new week starts when the lesson and the check-in are both in.
- **Scores:** the Insomnia Severity Index has seven items scored 0 to 4. Two mood questions flag follow-up at 3 or more.
- **Data:** the sample set has 26 invented patients and three partners. All visitors share it, and **Reset sample data** clears it for everyone.
- **One image:** the `Dockerfile` builds the page and, when `DATABASE_URL` is not set, runs its own PostgreSQL 15 that starts fresh.
- **Request log:** keeps a listed operation name or "Other", the outcome and time, with no health data. The page's Access health and reset calls are not logged.
- **Tests:** pytest runs against a real PostgreSQL, and Vitest covers the formatting helpers.
- **Not included:** sign-in and roles, consent, an audit trail, a mobile app or links to clinical record systems. It is not a medical device.
