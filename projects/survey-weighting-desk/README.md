# Survey Weighting Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://survey-weighting-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An agency surveys residents about a benefit program, but older people and graduates answer more
often than others, so the raw totals mislead. This desk adjusts the answers to match the
population, shows what changed, and lists where outreach should go next.

**Live demo: [survey-weighting-desk-demo.tanglement.dev](https://survey-weighting-desk-demo.tanglement.dev)**

All respondents, answers and population shares are invented.

![Weighted survey results beside the raw totals, with the sample compared to the population](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/survey-weighting-desk/docs/main.webp)

## Try it

1. Tick **Age**, **Gender**, **Region** and **Education**, set **Weight cap** to 5 and press **Run weighting**. 50.9% have heard of the program, against a raw total of 58.5%.
2. Set **Weight cap** to 1.3 and press **Run weighting** again. A warning says one group is still off by 12.3 points.
3. Under **Where to reach out next**, change **Question** to **Would you enroll if you qualified?** The list changes its order. Open **SQL behind this table** to read the query.
4. Under **Project file**, press **Open** on the earlier run with cap 5. The numbers from step 1 come back.
5. Press **Download method note** for a written record of that run.

## What it does

| Part | What it does |
|---|---|
| Weight by | Pick up to four traits and how far one person's weight may go |
| Cost of weighting | The effective sample: how many equal answers the weighted ones are worth |
| Who answered | Raw sample, weighted sample and population for each group |
| Where to reach out next | Groups by region and age, largest share of people answering no first |
| Project file | Saved runs to open again, and a method note for each |

## Why it is built this way

- **One trait is adjusted at a time.** The method is called raking. It repeats over the chosen traits until each group is within 0.05 points of the population, or 100 passes are done. Limit: it corrects the traits you tick, not the ones nobody measured.
- **No single person can speak for a crowd.** Each weight stays between 1 divided by the cap and the cap. Limit: a tight cap leaves the sample short of the population. Above half a point, the screen says by how much.
- **Weighting has a price, and it is shown.** With cap 5, 1,200 answers are worth 827, and the margin is worked out from 827. Limit: the margin assumes a simple random sample. It does not cover people who refused to answer.
- **The method note comes from the saved run.** It is written from the stored weights at the moment you download it. Limit: only the newest 50 runs are kept, and the note goes with its run.

![Outreach list with the SQL query behind it, and a warning that the cap left a gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/survey-weighting-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|traits and cap| F[Flask API]
  F --> R[Raking in plain Python]
  R -->|one weight per person| D[(SQLite)]
  D -->|run, results, outreach query| F
  F --> N[Method note]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, SVG charts with `d3-scale`, built with Vite |
| API | Python 3.11, Flask, served by Gunicorn |
| Data | SQLite, plain SQL with parameters |
| Weighting | Written in Python, no statistics library |
| Tests | pytest for the weighting and the API, Vitest for the page |

## Run it

Needs Python 3.11 and Node 22. The database is a file made at the first start.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm test && npm run build && cd ..
pytest
gunicorn --bind=127.0.0.1:8080 'surveyweight.app:create_app()'   # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in. Everyone on the same copy sees the same saved runs.
- **Storage:** set the file with `DB_PATH`. By default it is `survey.db` in the system's temporary folder. In a container it is lost when the container is replaced.
- **Outreach estimate:** the size of a group is its region's share times its age share, which assumes the two are independent. Groups with fewer than 30 responses are marked "few".
- **Queries:** values go in as parameters. The question name goes into the SQL text only after it is matched against a fixed list.
- **Limits:** the cap must be from 1 to 20. A request body over 10,000 bytes is refused.
- **Data:** 1,200 respondents from a seeded generator, so each install starts with the same survey.
- **Tests:** targets are met, weights stay inside the cap, bad requests are refused, and old runs are dropped.
- **Not included:** file upload, sign-in and survey design weights.
