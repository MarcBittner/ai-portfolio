# Cell Fade Explorer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cell-fade-explorer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A battery engineer needs to know which cells on the test bench wear out too fast, and why. One
cycle holds tens of thousands of readings, too many to draw, and a careless chart can hide the
short voltage drop that matters. This app compares eight cells, opens a cycle, and says when
the chart is hiding that drop.

**Live demo: [cell-fade-explorer-demo.tanglement.dev](https://cell-fade-explorer-demo.tanglement.dev)**

All cells, suppliers and readings are invented.

![Eight cells on test, with the capacity fade chart below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cell-fade-explorer/docs/main.webp)

## Try it

1. In **Cells on test**, press "cycle 212" in the row of B-02. The line above the voltage chart reports a sudden dip of 407 mV and says the chart draws it.
2. Set **Downsampling** to **Every Nth sample**. The line turns red and says **This chart is hiding it**.
3. Press **Zoom to the dip**. The server sends that window in full and the dip is back. Press **Show whole cycle** and set **Downsampling** to **Keep peaks (min and max)**.
4. In **Capacity fade**, click a point on a line. That cycle opens below, and **Incremental capacity** compares it with cycle 1.
5. Type a note in **Finding for** and press **Save finding**. It appears under **Saved findings**.

## What it does

| Part | What it does |
|---|---|
| Cells on test | Retention, resistance growth, knee, projected 80% cycle, status and voltage dropouts for eight cells |
| Capacity fade | Retention by cycle for the cells you tick, with a line at 80% |
| Voltage and current over time | One cycle, thinned by the server, with the size of its deepest sudden dip |
| Incremental capacity | The dQ/dV curve of the open cycle beside that of cycle 1 |
| Saved findings | Notes on a cell and cycle, shared by visitors |

## Why it is built this way

- **The deepest dip stays on the chart.** The default setting keeps the lowest and highest reading of each bucket, so a dip of three readings is drawn from a cycle of 87,846. A second, smaller dip in the same bucket can be lost: one of 200 mV, placed 3 seconds after the main one, was.
- **The page says when a chart hides the dip.** The server measures the deepest dip in the full data and how much of it is left after thinning. Below 80% the page warns. It follows one dip per window and ignores those under 50 mV.
- **Zooming brings the raw readings back.** Thinning happens on the server, to at most 2,000 points for the page. A window of 199 seconds came back whole. One of 400 seconds was thinned again.
- **A knee needs a clear change of slope.** The knee is the cycle where fade speeds up. Two straight lines are fitted, and it counts only if the second is more than 2.5 times as steep. A gentler bend is missed: a fade rate that doubled gave no knee.

![Capacity fade of four cells, with the knee and the voltage dropouts listed above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cell-fade-explorer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page with Plotly] -->|GraphQL| D[Django]
  D --> S[(sqlite3 file: cells, cycles, findings)]
  D --> T[Trace made on request from a fixed seed]
  T --> M[Thinning and dip check]
  M --> B
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 18, Plotly, built with Vite |
| API | Python 3.11, Django 5, GraphQL through `graphene-django` |
| Data | A `sqlite3` file through the Django models |
| Numbers | NumPy for traces, thinning, dQ/dV and the knee, pandas for the cell summary |
| Tests | pytest and Jest |

## Run it

Needs Python 3.11 or newer and Node 22. Run this in `projects/cell-fade-explorer`.

```bash
cd web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
export DJANGO_SETTINGS_MODULE=cellfade.settings
sh start.sh
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. Visitors share the findings list, which keeps the newest 40.
- **Data:** cycle summaries for 500 cycles of each cell are stored. Traces are not stored: they are made on request and stand in for a cycler's own data store. `start.sh` rebuilds the database, so a restart clears the findings.
- **Projection:** the 80% cycle is a straight line through the last 100 cycles, so it does not foresee a later knee.
- **Status:** a cell with both a dropout and a knee is shown as a dropout.
- **Tests:** pytest covers thinning, the dip measure, the knee, the dQ/dV curve and the GraphQL API. Jest covers zoom events, the hidden or drawn verdict and API errors.
- **Not included:** sign-in, import from real cyclers, limits on query cost.
