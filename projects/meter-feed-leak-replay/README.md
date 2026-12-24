# Which valve closures were really water?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://meter-feed-leak-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A leak system that reads water meters badly shuts off sites that have no leak, and stays quiet
while a real one runs. This app rebuilds a week of raw meter messages, says which shut-offs were
water and which were bad data, and tests a rule change before it goes to a client.

**Live demo: [meter-feed-leak-replay-demo.tanglement.dev](https://meter-feed-leak-replay-demo.tanglement.dev)**

All sites, meters and readings are invented.

![Six valve closures checked against the raw meter rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/meter-feed-leak-replay/docs/screenshot.png)

## Try it

1. The first screen reads **6 valve closures. Which were water?** Press **Rebuild from raw rows**. It becomes **2 water, 4 bad data, 1 meter blind.** Each closure says why.
2. In the box for Elm Street offices, keep 10 in **Litres per pulse** and press **Register EL-9120 and replay**. A **Missed leak** appears: water ran overnight and no valve closed.
3. On the Friday closure at Harbor tower, read the site manager's note. Press **Record as planned use**, then **Save and replay**. That closure turns into **Planned use**.
4. Press **Test the rule on this week**. A table scores six durations. Press **Use 45 minutes**: both leaks are still caught, with less water lost than at 60.
5. Press **Show raw rows** beside **Bad sample** to see the one counter value that caused it.

## What it does

| Part | What it does |
|---|---|
| Closure list | Each shut-off from the current feed, checked against the rebuilt data, plus leaks it missed |
| Blind meter box | Holds readings from an unknown serial until its pulse factor is registered |
| Raw rows | The messages around one closure, with litres under both readings of the feed |
| Flow by site | A week per meter, showing estimated and blind periods |
| Rule test | Scores several durations: leaks caught, wrong closures, litres lost |
| Feed quality | Resends, conflicts, bad samples, late rows, gaps, reboots, rollovers, rejects |
| Your own readings | Paste or upload a CSV and set each site's hours and limits |

## Why it is built this way

- **Raw messages are never edited.** Cleaning is a set of SQL views over them. Registering a meter and reading the views again replays the whole week.
- **A pulse factor is never guessed.** A serial with no registered factor is held, and the meter is shown as blind. Reusing the old factor would read the new meter ten times too low.
- **A counter drop has two meanings.** Near the top of the 16-bit register it is a rollover. Anywhere else it is a reboot, and only the pulses since then are counted.
- **A silent gateway keeps its volume and loses its timing.** The litres are spread across the gap. They count toward a night leak only if the whole gap is outside working hours.
- **Planned use has a ceiling.** It holds a night alarm only while flow stays under that limit, lasts at most 12 hours, and never silences a burst.

![The rule test table with the advised duration](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/meter-feed-leak-replay/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React app] -->|JSON| A[FastAPI]
  A --> P[Parse and reject bad rows]
  P --> D[(SQLite in memory: raw rows and views)]
  D --> R[Leak rule]
  P --> C[Current-feed reading]
  C --> R
  R --> V[Verdict per closure and rule test]
  V --> B
```

## Stack

| Layer | Choice |
|---|---|
| Front end | React 18, TypeScript, Vite, charts drawn as SVG |
| API | Python 3.11, FastAPI, Pydantic |
| Data | SQLite in memory, window functions in `schema.sql` |
| Tests | pytest, ruff, Vitest |

## Run it

Needs Python 3.11 and Node 22. From the project folder:

```bash
(cd web && npm ci && npm run build)
pip install -e ".[dev]"
python -m uvicorn leakreplay.main:app --port 8080
pytest -q && (cd web && npm test)
```

Or build the container: `docker build -t leak-replay . && docker run -p 8080:8080 leak-replay`.

## Technical details

- **Privacy:** no sign-in and no storage. Your settings live in your browser tab, and each request carries them. Uploaded readings are processed in memory and dropped.
- **Input:** CSV with `meter_id,device_serial,ts,counter`. Times need an offset. Rows that fail are listed with their line number.
- **Limits:** 2 MB, 40,000 rows, 20 meters, 60 serials, 62 days, 200 alarms. Working hours cannot run overnight. New meters in your own file start with Monday to Friday.
- **Current feed:** the comparison is a deliberately simple reading written for this demo. It is not any real product.
- **Data:** generated by fixed code in `sample.py`. The two leaks used to score the rule are listed there.
- **Tests:** hand-worked cases for each fault, the leak rule and the rule test totals, run in CI.
- **API:** `/api/evaluate`, `/api/sweep`, `/api/evidence`, described at `/docs`.
- **Not included:** live ingestion, a real valve link, holiday calendars, sign-in. One week is too little to set a live rule.
