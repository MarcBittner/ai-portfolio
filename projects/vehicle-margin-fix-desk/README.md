# Vehicle margin fix desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vehicle-margin-fix-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A spacecraft ships in 26 working days and misses two of its limits. Seven leads each
ask for a fix that is right for their own part, and most fixes take margin from somebody else. This
page is for the engineer who signs off the whole vehicle. It finds the set of fixes that works in
time, and whether a short test should come first.

**Live demo: [vehicle-margin-fix-desk-demo.tanglement.dev](https://vehicle-margin-fix-desk-demo.tanglement.dev)**

The spacecraft, its test runs and the fixes are invented.

![The vehicle as built, with two limits missed and the seven fixes asked for](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vehicle-margin-fix-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says **No go**: delta-v and gas time are under the 90% bar.
2. Press **Take every ask**. Both are cured, but the vehicle is now too heavy to launch and 5 days late.
3. Press **Find the set that closes**. Two fixes are enough, ready on day 21 of 26. Each row says what fails without that fix, or what it would break.
4. Read **Test before you cut metal?** One day with the flow meter has a 30% chance of sparing the new nozzle, and a 20% chance of showing that this set is not enough.
5. Under **What would change this answer**, press **Add this run**. One weak hot-fire turns the answer, which stays in sight at the top, to **No go**. Press **Find the set that closes** again.

## What it does

| Part | What it does |
|---|---|
| Must hold | Delta-v, gas time, heat and launch mass against their limits, with the chance that each holds |
| What each lead asks for | Ticks fixes in and out, and shows what each does to the four margins |
| Test before you cut metal? | Tests that may spare more days than they take, with the odds |
| Crews and the one test stand | The order of work that finishes soonest |
| What would change this answer | Runs left out, a form for the next run, and the value at which the set stops closing |
| Decision note | Plain text to paste into a message |
| Your data and rules | Edits or pastes the five tables, and changes the limits |

## Why it is built this way

- **Fixes are judged on the whole vehicle.** More solar power makes gas sooner, and also more heat than the radiator can shed. The model joins mass, water, power, heat and thrust, and tries all 128 combinations of the seven fixes. The limit: it is a first-order model for sizing, with no orbit or burn plan in it.
- **A promise is not a measurement.** The gain a lead expects from a fix carries its own doubt, 25% at one sigma. The limit: that number is one guess for all fixes, which you change under **Your data and rules**, and added mass and water are taken as given.
- **More runs do not repair a meter.** Repeating a hot-fire shrinks the scatter and leaves the meter error as it was, so the page can prefer one day of calibration to six more firings. The limit: it treats a handful of runs as normal, which makes few runs look a little surer than they are.
- **Runs left out stay in sight.** One hot-fire in the sample was dropped as a cold start. The page shows the chance with it back in. The limit: it does not judge that choice.

![The set that closes, the reason for each fix, and the odds of testing first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vehicle-margin-fix-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Tables and rules] --> P[parse.ts: checks each line]
  P --> M[model.ts: physics and spread]
  M --> L[plan.ts: sets, order of work, tests]
  L --> R[React page]
  F[FastAPI] -->|built files| R
```

## Stack

| Layer | Choice |
|---|---|
| Page and model | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn for the built files |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/vehicle-margin-fix-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest -q
uvicorn marginfix.main:app --app-dir src --port 8080
```

## Technical details

- **Privacy:** the model runs in the browser. Tables, rules and ticks stay in that browser's local storage and are not sent to the server.
- **Chance:** margin over spread on a normal curve, one limit at a time. For a set that closes, the page also gives the least chance that the four hold together: 100% less the four misses.
- **Leaks:** lost water counts as still on board through each burn, the worst case for delta-v.
- **Order of work:** each crew builds one fix at a time, and one test stand is shared. 3 days of close-out follow.
- **Input limits:** at most 7 fixes, 6 tests and 60 rows in a table. A faulty table is refused with the line and column, and the last good one stays.
- **Tests:** `web/src/engine/model.test.ts` checks the formulas and the schedule against cases worked out by hand. `web/src/sample.test.ts` checks the sample.
- **Not included:** accounts, shared plans, cost.
