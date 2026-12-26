# New line opening check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://new-line-opening-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A plant wants to open a new production line. One person keeps the list of doors, another keeps the network list, and each list shows only half of a route.
This page reads both as one, shows who can get to things they are not cleared for, and picks what to close by opening day without stopping the line.

**Live demo: [new-line-opening-check-demo.tanglement.dev](https://new-line-opening-check-demo.tanglement.dev)**

The plant, its people, prices and times are invented.

![Fifteen open routes, with the truck drivers' route to the signing key](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-line-opening-check/docs/screenshot.png)

## Try it

1. Press **Show me this route**. Truck drivers walk from the dock onto the line, plug into a live wall port, read the taped password and reach the signing key. Press **Door list alone** and **Network list alone**: neither shows this route.
2. Press **Work out what to close**. The answer is yes on day 21, for $87,700 over 26 weeks. A guard fills the gap for 6 weeks, until the two-door lock is built.
3. Set **Line time you allow (person-minutes a shift)** to 40. The lock no longer fits, so the guard stays for good. That costs $20,000 more, and the page says why.
4. Set **Opening day (days from today)** to 14. The answer is no, with a route that stays open and the first day that works. Press the button that starts with **Move the opening**.
5. Press **Write the decision note**. Each owner gets a list with the last day to order.

## What it does

| Part | What it does |
|---|---|
| **Who can get to what** | One field for each group and protected thing: cleared, open or no route. "Cleared" is your ruling, not a government clearance. Press one to see its route, step by step and on the map. |
| **What to close** | The cheapest plan within your limits. You can rule a fix out or insist on it. |
| **Fixes that are not in the plan, and why** | Each left-out fix with its reason: it stops work, comes too late, takes too much line time, or costs more. |
| **What another opening day would change** | The days on which the plan changes, with cost, line time and stopgaps. |
| **Decision note** | The answer as text, sorted by owner, with order dates and NIST SP 800-171 numbers. |
| **Use your own site** | The whole site as text. Change it, paste your own or open a file. |

## Why it is built this way

- **A route can cross from doors to network and back.** A step can also need something picked up on the way, such as a password seen in a room. Limit: the page knows only the ways you list.
- **A fix that stops work does not count.** Each group has places it must still reach. Ending the vendor's service line and locking the wall ports would together stop the remote service, so that pair is refused. Limit: it knows only the places you say a group must reach.
- **Security time is counted.** Seconds added to each use, times uses in a shift, gives person-minutes. Limit: it is a sum, not a model of queues at shift change.
- **Late fixes get a stopgap, and the bill includes it.** The search weighs both together. Limit: a stopgap stays until the last late fix is in place.
- **The cheapest plan is searched, not guessed.** Tests try each combination on the sample and on 400 small made-up sites. Limit: on a very large site the search stops early, and the page says so.

![The plan for day 21 with its stopgap and the other opening days](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-line-opening-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Site text] --> R[Reader with line checks]
  R --> O[Routes for each group]
  O --> P[Search for the cheapest plan]
  L[Day, line time, rulings] --> P
  P --> N[Reasons and decision note]
  S[FastAPI server] -->|page files only| B[Browser runs all of this]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and page | TypeScript, React 18 |
| Build and tests | Vite, Vitest |
| Server | Python 3.11, FastAPI, Uvicorn |
| Server tests | pytest |

## Run it

You need Node 22 and Python 3.11.

```bash
cd projects/new-line-opening-check/web
npm ci
npm run build
npm test
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn linegate.main:app --app-dir src --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the site text stays in the browser tab. The page's security policy blocks requests from its script, and the server has no address that takes data.
- **Limits:** up to 14 groups, 8 things, 90 ways and 24 fixes. Wrong lines are named by number, and the last good site stays on the page.
- **Data:** one invented plant with 18 ways and 16 fixes. The prices, days and seconds are made up.
- **Tests:** small sites worked out by hand, the sample's cost and minutes by hand, wrong input, and a site at the limits.
- **Not included:** no link to a badge system or a firewall, no legal export decision, no attack tools, no AI model. A fix supports a NIST requirement. It does not prove that the requirement is met.
