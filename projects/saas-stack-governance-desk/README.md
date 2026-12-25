# SaaS stack governance desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small organization often learns what software it runs only when an auditor asks. This app
takes one list of systems and shows who owns each, which tools could be dropped to save money
and which audit controls have something to show.

There is no live demo at the moment. Run it on your own machine with the commands below.

The organization, its systems and its costs are all invented.

![The registry of systems with owners, sign-on settings and gaps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-stack-governance-desk/docs/main.webp)

## Try it

1. Open the page. The **Registry** tab lists 16 systems, three without an owner, and 14 gaps.
2. Open **Stack**. It shows a yearly saving of $20,268 out of $109,890, from four retirements and one reduction in seats.
3. Open **SOC 2**. None of the five controls is credited.
4. Open **Plan** to see the fixes ordered by week.
5. In the registry box, give the three unowned systems the owner "it", press **Assess** and open **SOC 2** again. The system registry control is now evidenced.

## Screens

| Screen | What it does |
|---|---|
| Registry | Owner, data held, single sign-on, multi-factor and data flows, then the gaps |
| Stack | Overlapping tools to retire and under-used seats to cut, with yearly savings |
| SOC 2 | Five controls with their status, failing systems and the evidence to collect |
| Plan | Owners to assign, controls to fix and tools to retire, by week |

## Why it is built this way

- **One list feeds the four views.** The registry is sent with each assessment, so the views agree. Nothing is saved on the server.
- **Fixed rules, no model.** The same registry gives the same figures.
- **A clean control is not yet credited without a file.** Outside endpoint protection, a control with no failing system counts as evidenced only if some system lists an evidence file. The file need not belong to that control, and its contents are not read.
- **Some bad input is refused.** An empty list, or a system without an id or name, returns an error. Other fields are converted loosely and are not checked closely.

![The five controls, with the failing systems for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-stack-governance-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page with JSON box] --> A[FastAPI app]
  A --> V[Input check]
  V --> I[Inventory and gaps]
  V --> R[Retire and resize rules]
  V --> C[Control rules]
  I --> P[Plan]
  R --> P
  C --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML file |
| Data | A sample registry in code, none stored |
| Model | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn ssg.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Retiring:** within one category, the kept tool is chosen by vendor report, then single sign-on, owner, active users and cost. Sharing a category is taken as overlapping.
- **Seats:** a paid tool that is being kept and is used by under half its seats is resized to its active users plus 15 percent, at least one seat.
- **Savings:** they assume moved users cost nothing extra and ignore the work of moving.
- **Controls:** the ids follow SOC 2 numbering, but the five are a small planning subset, not the standard's text or an audit opinion. Single sign-on is not required for finance systems.
- **Limit:** at most 200 systems.
- **Not included:** sign-in, storage and connections to real systems.
