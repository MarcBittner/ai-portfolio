# Blocked Hours Coverage Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://blocked-hours-coverage-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An IT support team can meet its reply target while colleagues in another time zone sit blocked half
the day. This app replays last month's tickets under a new coverage plan. It shows the manager how
many working hours staff get back, what that costs, and which rule each option breaks.

**Live demo: [blocked-hours-coverage-desk-demo.tanglement.dev](https://blocked-hours-coverage-desk-demo.tanglement.dev)**

The sites, team, tickets, ratings and prices are invented.

![The reply target is met, staff still lost 244 hours, and the steps that help](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/blocked-hours-coverage-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says that your reply target is met and that staff still lost 244 hours. London loses 127 hours a week per 100 staff, and the limit is 40.
2. Next to "Boston specialist starts at 07:00" press **Apply this step**. London's gap shrinks from five hours a day to three.
3. Press **Apply this step** for the app approvals, then for the outside night line. The page turns green: **Each site is inside your limit**, for 23,000 a year.
4. Under **Two rules, and what each one costs** press **See the plan without the donor rule**. The plan now breaks a rule. Press **Hold the donor rule again**.
5. Press **Write the case**. It states the problem, the request, the effect and the limits in half a page.

## What it does

| Part | What it does |
|---|---|
| What to change next, one step at a time | Tries each single change on the same tickets, with hours, price and warnings |
| Who is at work when | The day of each site against the shifts, before and after a clock change |
| Lost working time by site | Hours lost today and with the plan, and the ratings from the log |
| Your plan in detail | Shifts, outside help, rota, limits and the price of two rules |
| The tickets that cost most | Who took each ticket, when, and what it cost |
| The case for your leadership | Half a page of text to copy |

## Why it is built this way

- **It counts lost working hours, not reply times.** `_lost_until` in `replay.py` counts the hours of a site's working day until the ticket is solved, times the people it stops. Limit: a slowed person counts as a third, which is a guess you may not share.
- **Clock changes are real.** Times are kept per time zone. In the sample the London gap is five hours in the first week and four after the US clocks move. Limit: public holidays are not known.
- **A night has a price the next day.** After a page the person rests 11 hours and starts later, so the morning loses cover. A rota of fewer than four people is marked as a broken rule. Limit: labour law differs by country and is not checked.
- **One bad day does not make a plan.** When a single ticket gives 60 percent or more of a gain, the step is marked and goes down the list. The other steps say how many tickets give most of the gain: three for the night line in the sample. Limit: a month of tickets is still a small sample.
- **Holding a rule has a price tag.** The log is replayed with and without the donor rule, so the manager sees the hours it costs and the records an outside firm would open. Limit: the donor mark in your ticket table is taken as given.

![The plan inside the limit, with the steps left over and the gaps by site](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/blocked-hours-coverage-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: plan and tables] --> A[FastAPI]
  A --> T[tables.py: read and check]
  T --> R[replay.py: shifts, queue, pages, rest]
  R --> S[Summary by site and ticket]
  R --> V[Each single change, tried again]
  S --> C[case.py: text for leadership]
  S --> B
  V --> B
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Replay and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/blocked-hours-coverage-desk
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn coverdesk.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores no table. The browser keeps the plan and your tables and sends them with each request, so a restart loses nothing.
- **Your own tickets:** press **Use your own tickets** to edit four CSV tables, or read them from a file. A wrong line is named.
- **Queue:** the ticket that stops the most people goes first, then the oldest. Work that does not fit before a shift ends goes on at the next one.
- **Limits:** 400 tickets over 62 days, 12 people, 8 sites, 300 KB. A shift lasts at most 11 hours.
- **Tests:** the lost hours of single tickets were worked out by hand.
- **Not included:** a link to a ticket system or device manager, sign-in, sick days, and other work of the team. Today's hours are replayed too, not read from the log. Tickets are assumed to come first, so real waits can be longer.
