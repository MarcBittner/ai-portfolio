# Carrier Delivery Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://carrier-delivery-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A team that sets up insurance carriers on a property and casualty platform is asked for new
products, new states and moves off old systems. This app turns a sales note into requirements,
fits the hours onto the team and says whether the date can be met.

**Live demo: [carrier-delivery-bench-demo.tanglement.dev](https://carrier-delivery-bench-demo.tanglement.dev)**

All people, carriers, hours and history are invented.

![Waiting carrier requests and the booked hours of each engineer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carrier-delivery-bench/docs/main.webp)

## Try it

1. Press **Reset sample data**. The cards under **Can we say yes?** show Harbor Mutual 2 weeks late, Prairie Farm Mutual 1 week late and Coastal Indemnity on time.
2. Under **Carrier requests**, with Harbor Mutual selected, press **Fit to bench**. It reads "Not by Feb 8" and lists who would do each requirement and when.
3. Under **Where delivery time goes**, press **Mark automated** on **Key rate tables in from filing spreadsheets** and on **Re-check sample premiums by hand**. Press **Fit to bench** again. It now reads "Yes".
4. Press **Commit to bench**, choose Prairie Farm Mutual and press **Fit to bench**: 2 weeks late. Tick **Move product feature work out of the way** and fit again: 1 week late, at a cost of 117 hours of product work.
5. Press **Show scope draft** for the in-scope list, acceptance criteria and open questions.

## What it does

| Part | What it does |
|---|---|
| Can we say yes? | A verdict for each waiting request against the current bookings |
| Bench: booked hours per engineer | A 12 week grid that colours each week by how booked it is |
| Carrier requests | Turns a note into requirements, takes answers, fits and commits the plan |
| Where delivery time goes | Ranks repeated manual steps and lets you mark one automated |
| Show scope draft | Text to send to Sales |

## Why it is built this way

- **An open question is planned at its largest answer.** Answering it can lower that requirement's hours, not raise them. Limit: a need that the rules miss is not counted at all.
- **Requirements come from fixed rules, not from a model.** Each one quotes the piece of the note that matched. Limit: they match keywords, so "We do not need billing" still creates a billing requirement, and "Add earthquake cover" creates none.
- **One person gets at most 20 hours a week on one requirement.** Limit: the same person can take more hours on another requirement that week, and dependencies between requirements are ignored.
- **Product work moves only when the move box is ticked.** The fit shows how many hours that costs. Limit: a plan that misses its date can still be committed.
- **Writes take one database lock, so two commits do not book the same free hour.** Limit: the sample data already starts with one engineer over capacity.

![A plan fitted to the bench, with its verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carrier-delivery-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Service]
  S --> R[Requirement rules]
  S --> P[Planner]
  S --> D[(PostgreSQL)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Data | PostgreSQL through psycopg |
| Queries | SQL files for the bench rollup and the ranking, with a window function and a median |
| Page | One HTML file with inline script |
| Tests | pytest against a real database |

## Run it

Needs Python 3.11 or newer and an empty PostgreSQL database with UTF8 encoding. The app drops and recreates its tables at each start, so do not point it at data you keep. Change the address below to yours.

```bash
cd projects/carrier-delivery-bench
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
export DATABASE_URL="postgresql://user:password@localhost:5432/bench"
.venv/bin/pytest -q
.venv/bin/uvicorn delivery_bench.app:app --port 8080
```

## Technical details

- **Planner:** it takes the largest requirement first and fills the earliest week with free hours in the needed skill, starting from week 2.
- **Privacy:** there is no sign-in. Visitors share one bench, so a note you edit and draft is visible to others, and anyone can reset it.
- **Data:** eight engineers, their bookings, three carrier requests and a history of manual steps, all written into the code and loaded at start.
- **Limits:** a note is 1 to 1500 characters. A request cannot be redrafted or planned while it is on the bench.
- **Tests:** they include note reading, estimates, the planner's skill and weekly limits, commit and undo, refused input and resets during reads.
- **Not included:** holidays, time zone overlap, dependencies between requirements and a separate copy of the data for each visitor.
