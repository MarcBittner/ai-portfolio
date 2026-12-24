# Store routine fit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://store-routine-fit-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)

Head office wants every store to count its sales floor with RFID before opening. Some stores cannot fit that into the morning, so they skip it, and nobody hears about it until online orders ship short. This app builds the day of each store, shows what breaks, and finds the change that makes the routine fit.

**Live demo: [store-routine-fit-demo.tanglement.dev](https://store-routine-fit-demo.tanglement.dev)**

All stores, staff and figures are invented.

![Nine stores with what breaks in each and the advised decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-routine-fit/docs/screenshot.png)

## Try it

1. On **Release**, read the headline: 6 of 9 stores would drop steps. Set **Extra paid hours you can fund** to `28`. Queen Street, Toronto moves from Hold to **Add a 4 hour shift**.
2. Press **Canyon Avenue flagship**. The count is skipped. More hours do not help, because the store is short of handhelds.
3. Set **Change tested** to **Buy one more handheld** and **What goes wrong** to **Trained 1 calls out**. The plan is built again and every step still fits.
4. Back on **Release**, set the decision for that store to **Release as it is (does not fit)** and press **Release to 8 stores**. The release is refused with the reason. Press **Take all advice**, release again, and press **Download store day cards**.
5. On **Routine steps**, press **Add a step**, set its minutes to `180`, and press **Check all stores again**. Now 7 of 9 stores would drop steps.

## Screens

| Screen | What it does |
|---|---|
| Release | Status, advice and weekly value per store, two limits to set, and the release check |
| Store day | Who does what in each quarter hour, what is skipped, and every change that was tested |
| Routine steps | Edit the work, time window, skill and order of each step, or add one |
| Stores and money | Edit a store, bring your own list as CSV or pasted rows, change the cost assumptions |

## Why it is built this way

- **"Does not fit" is a proof.** A quick search looks for a plan first. If it finds none, an exact solver (HiGHS) decides. When the solver runs out of time, the screen says so and the store does not pass.
- **A good day is not enough.** Protected steps must also fit when any one person is missing or the truck is two hours late.
- **Fixes are tested, not guessed.** Each change is applied to the store and all its days are planned again. That is how it finds a store where a handheld helps and paid hours do not.
- **Old problems are not blamed on the new routine.** The app also checks each store without the count and marks what already fails today.
- **The server trusts nothing on screen.** A release works every store out again and refuses the whole list if one store fails.

![The day of one store with the skipped count](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-routine-fit/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens, changes kept in the browser] -->|JSON or CSV| A[FastAPI input checks]
  A --> R[Release rules, fixes and weekly value]
  R --> Q[Quick search] -->|no plan found| H[HiGHS exact solver]
  A --> C[Answers kept in memory] --> R
  R --> D[Store day cards as CSV]
```

## Stack

| Layer | Choice |
|---|---|
| Screens | TypeScript, React 18, Vite |
| API | Python 3.11, FastAPI, Pydantic |
| Solver | HiGHS through SciPy, NumPy |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t store-routine-fit .
docker run -p 8080:8080 store-routine-fit
```

## Technical details

- **Rules in the plan:** quarter hours, shifts, half hour breaks, skills, handhelds, floor cover, time windows, step order, and an earliest start per store for local rules.
- **On a call-out:** a trained person may stand in for the lead, and the floor may run one person short, never empty.
- **Weekly value:** fewer short orders plus fewer lost sales, minus count hours, extra hours and the cost of the change. Each figure can be edited. They are assumptions, not measurements.
- **Advice:** picks the best total across stores within the paid hours and the days you allow.
- **Privacy:** the scenario stays in the browser. The server writes no visitor file. It keeps recent results in memory only, up to 400 stores. Visitors do not see each other's changes.
- **Limits:** 12 stores, 14 steps and 16 shifts per roster. The search for fixes stops after about 45 seconds per store.
- **Tests:** plans are checked person by person, and the solver is compared with brute force on 60 small days. The value of a week is checked against a sum done by hand.
- **Not included:** links to scheduling, RFID or till systems, shrink, combined fixes, and peak season weeks. A release makes a file. It sends nothing to stores.
