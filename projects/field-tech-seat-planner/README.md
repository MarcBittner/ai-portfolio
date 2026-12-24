# Field Tech Seat Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-tech-seat-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A field technician gives notice. The usual answer is to hire again in the same city, because that office logs many
tickets. This planner reads the ticket export, works out which offices really need hands on site, and says whether to
refill the seat, move it or close it.

**Live demo: [field-tech-seat-planner-demo.tanglement.dev](https://field-tech-seat-planner-demo.tanglement.dev)**

The company, its offices, tickets and prices are invented.

![The advice to move a seat, with the cover map](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-tech-seat-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says **Move the Tulsa seat to Nashville**. Tulsa is number 2 of 20 by on-site tickets, but 252 of its 330 were help desk work.
2. Press **1. Help desk has 25 h spare**. The advice turns into **Refill the seat in Tulsa**. The move is refused, because the help desk would be 0.9 hours a week short.
3. Press **2. Technicians keep 70% of walk-ups**. The help desk takes on less, and the move to Nashville is back.
4. Press **3. Test this advice**. Huntsville costs $108 a year more than Nashville but holds in 5 of 7 cases, Nashville in 2. The page says to hire in Huntsville first.
5. Press **Decision note** for a text to send on, with the cover plan until the hire starts.

## Screens

| Screen | What it does |
|---|---|
| Decision | The advice, a cover map, your limits, the price of each option and what it is made of, and each technician's load |
| Offices | On-site tickets against hands-on hours for each office, and why it is covered as it is |
| Ticket playbook | Sets who fixes what: needs hands, help desk, or ship a part |
| Your data | Takes your own offices, seats and ticket export as CSV, and lists the rows it could not use |

## Why it is built this way

- **Ticket counts mislead, so hours are split.** The playbook separates work that needs hands from walk-ups the help desk could fix. When a seat leaves, its walk-ups move to the help desk and must fit there. This is only as good as the ticket categories.
- **A new seat brings new walk-ups.** An office with no technician logs few of them. The planner estimates what a new seat would draw from the rate per person at offices that have one. It is one average for all offices.
- **Visits come from the ticket dates.** Each office's log is replayed to count the fewest visits that meet the deadlines, and one visit clears the open tickets. It assumes past weeks look like the next ones.
- **Each listed office is priced as the new home.** For each one, SciPy's `milp` solver finds the cheapest mix of driving and partner call-outs that keeps technicians within their hours. A test shows a case where taking the biggest saving first is worse. A city with no office is not considered.
- **A cheap answer can be refused.** The page shows cash and priced working time apart. An option that overloads a technician's own office or the help desk stays in the full list with the missing hours. If all fail, the page names what to fix. The limits are the ones you type in.

![Which candidate city still holds when one assumption changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-tech-seat-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps your settings] -->|settings and own CSV| A[FastAPI]
  A --> T[tickets.py: read and reject rows]
  T --> D[demand.py: hands, walk-ups, visits]
  D --> P[plan.py: price every city, refuse, advise]
  P --> S[SciPy milp]
  P -->|advice, options, note| B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Solver | SciPy `milp` |
| Front end | React 18, TypeScript, Vite, d3-geo with the us-atlas map |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t field-tech-seat-planner .
docker run -p 8080:8080 field-tech-seat-planner
```

Then open `http://localhost:8080`.

## Technical details

- **Privacy:** the server writes no settings, tickets or pasted files to disk. Settings and pasted files are kept in the visitor's browser and travel with each request, so visitors do not see each other's work and a restart does not lose it.
- **Your export:** common header names, dates like `2026-09-14` or `9/14/2026` (month first), and minutes or `h:mm` are read. A missing time gets the middle value of its category. An unknown category counts as hands-on until you choose. A row with an unknown priority is listed, not used.
- **Size limits:** 40 offices, 60 seats, 20,000 tickets and 4 MB a request. A plan that takes over a minute is stopped.
- **Simplified:** drive time is straight-line distance with a road factor, at 60 mph. Public holidays are ignored. A technician drives out and back for each visit, and one partner price covers every city. Work an office needs is averaged over the week, so a sudden rush is not modelled. The map shows the United States only.
- **Checks:** the rule tests use small cases worked out on paper, with the sums in the comments.
- **Not included:** flights, technicians' skills, hiring costs, and a live link to a service desk. There is no language model; the advice comes from rules.
