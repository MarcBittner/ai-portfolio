# Store Hours Give-back

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://store-hours-giveback-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Finance asks a retail chain to take hours out of store labor. An equal cut everywhere looks fair, but in some stores it quietly ends the morning stock count, and online orders start to ship short.
This tool runs every store's daily routine half hour by half hour. It says which stores can give hours, which cannot, and why.

**Live demo: [store-hours-giveback-demo.tanglement.dev](https://store-hours-giveback-demo.tanglement.dev)**

All stores, rosters, costs and rules in the sample are invented.

![The decision screen: hours to give back, and a flat cut next to the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-hours-giveback/docs/screenshot.png)

## Try it

1. Open **Decision**. Finance wants 120 hours. The answer is 105. The table shows what a flat cut would break: 26 RFID counts stop fitting, and the week ends $7,134 worse off.
2. Press *See what blocks Harbor Street*. The one RFID reader is busy until the doors open, so on Monday the morning floor refill gets 1 of its 3 hours.
3. Under **What would fix it**, press **Apply** on *Give the store one more RFID reader*. It beats adding 28 hours of labor, and the routine now fits every day.
4. Press **Back to the decision**. The answer is now all 120 hours, and the reader is charged at $35 a week. Press *Release 6 stores that fit*, then **Store brief** for one store's roster and routine.
5. Change **Finance wants out of store labor** to 60. Released stores whose plan moved now say **Changed since release**.

## Screens

| Screen | What it does |
|---|---|
| Decision | The ask, the answer, a flat cut next to the plan, each store with its reason, and a note to finance |
| Store day | One store's day by half hour, what does not fit and why, priced fixes, and an editable roster |
| Routine standards | Minutes per task and the cost of undone work, to edit |
| Your data | Store and roster sheets as CSV: paste, open, check, download |

**Trade in that week** switches to a peak week with more visitors, units and orders on the same rosters. In the sample, no store fits it without repairs.

## Why it is built this way

- **Total hours are not enough.** Work is placed in half-hour slots, after selling cover and meals, within each job's time window. Limit: one fixed traffic curve.
- **The placement is searched, not guessed.** Tests compare 700 small random days with an exhaustive search. Limit: the order of importance is fixed, and meals are set first.
- **Reasons are tested.** To name what is missing, the day is run again with unlimited people, then with one more reader. Limit: only people and readers are tried.
- **Repairs are charged.** Hours a repair adds are taken off the answer. Added wages, readers and change pay come off the net. Limit: what a repair wins back shows on **Store day**, not in that net.
- **A store that does not fit is not released.** Each fix is priced by running the whole week again. If you accept a loss, the store brief names the work that is not expected. Limit: each fix changes one thing, so a repair may take several steps.

![One store's day: the count blocks the refill, and the fixes are priced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-hours-giveback/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[FastAPI server] -->|built files| B[React screens]
  B -->|stores, standards, ask| W[Web worker]
  W --> P[Place work in half hours] --> C[Price the week]
  C --> G[Give-back plan and fixes] --> B
  B <--> L[(Browser storage)]
  F[CSV sheets] -->|checked line by line| B
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, Vite |
| Planning | Plain TypeScript in a web worker, no solver |
| Server | Python 3.11, FastAPI and uvicorn, for the built files and `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
docker build -t store-hours-giveback .
docker run -p 8080:8080 store-hours-giveback
# then open http://localhost:8080
```

## Technical details

- **Privacy:** planning runs in the browser. Sheets are never uploaded. Changes are kept in that browser's storage, so visitors do not see each other's work. **Reset sample data** clears them.
- **Accuracy model:** stock accuracy falls by a set number of points on each trading day without a finished count. Lost points turn into short-shipped orders and lost floor margin at the rates on **Routine standards**. Straight-line rules, not a forecast.
- **Change pay:** inside a store's notice period, half the wage of a cancelled hour is still owed. This is a sample rule, not legal advice.
- **Limits:** hours are taken one at a time, cheapest first, so another mix could free a little more. Uncovered selling hours are shown but have no price, so a flat cut from the latest shift can look cheaper: in the sample it leaves 54.5 hours uncovered. Up to 24 stores, in half-hour steps.
- **Data:** one bad line and a sheet is refused, with the line number. A damaged saved session falls back to the sample.
- **Tests:** hour, accuracy and cost rules are checked against cases worked by hand.
- **Not included:** sign-in, named employees, skills and availability, and a link to a scheduling system. Released rosters leave as CSV.
