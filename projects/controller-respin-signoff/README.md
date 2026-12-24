# Release candidate built again: which test passes still count?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://controller-respin-signoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A late fix means a new release candidate, and the test tracker stays green with passes from the old one. This app is for the person who signs off a drone's controllers and app. It finds the passes that no longer count, plans what to run again, and says hold, on track or ready to sign.

**Live demo: [controller-respin-signoff-demo.tanglement.dev](https://controller-respin-signoff-demo.tanglement.dev)**

The drones, people, builds and test results are invented.

![RC4 on hold: the tracker shows 67 of 67 passed, but only 6 results count](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/controller-respin-signoff/docs/screenshot.png)

## Try it

1. The page opens on **Hold** RC4. The tracker shows 67 of 67 passed, but only 6 of them count. Press any cell that says **Run again** to see which change voided it.
2. Press **Leave** ch-228 out, ship MOB-398 **as a known issue**. That makes RC5, and 30 passes count. One test still does not fit, because there is a single C2 controller.
3. Press **Borrow a** C2 from the factory line. RC5 is on track, and the last test ends 45 minutes before the go/no-go.
4. Press **Fill in invented results for this plan**. One update fails, and a failed update can never ship as a known issue. Press **Send** C2 on 26.2 **through** 26.4 first.
5. RC5 is ready to sign. Press **Write the status post**.

## What it does

| Part | What it does |
|---|---|
| Verdict and problems | Says hold, on track or ready to sign, and offers steps that change the files |
| What counts | Every test on every controller, phone and vehicle, with the reason for each cell |
| Test plan | Books people, controllers and vehicles up to the go/no-go |
| What would clear the time problem? | A full new plan for each single step, with its cost |
| Status post | Text for engineering, product and leadership |

## Why it is built this way

- **A pass belongs to a build.** It moves to the next candidate only if no change between the two touches anything the test uses, directly or through another module.
- **Taking a change out is a change too.** Results that were run with it stop counting. Older results from before it can count again.
- **Update checks never carry over.** Updates, locked packs, factory checkout and the sanity run test the build itself, so every candidate needs them again.
- **Some faults cannot be known issues.** The app refuses one that touches flight safety, breaks an update, has no workaround or crashes too often. A known issue also excuses no failure once its fix is in the candidate. For the same reason it will not leave out a safety fix to save time.
- **People are not always the limit.** Each option is planned in full, so the page can show that another person does not help when one controller is the bottleneck.

![RC5: the test plan by controller, and what each single step would change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/controller-respin-signoff/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files, undo, table, plan] -->|four files| A[FastAPI]
  A --> F[files.py: read and check]
  F --> C[carry.py: which results count]
  C --> S[schedule.py: people, units, hours]
  S --> P[plan.py: verdict, steps, edits]
  P -->|edited files| F
  P --> T[Status post]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, uvicorn |
| Files | `PyYAML` for the release and the tests, CSV for results and issues |
| Screen | HTML, CSS and JavaScript, with the plan drawn as SVG |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/controller-respin-signoff
pip install -e ".[dev]"
pytest -q
uvicorn respin.main:app --port 8080
```

## Technical details

- **Your own release:** edit, paste or open the four files under **Use your own release**. Results and issues are CSV, so an export from a test or bug tool needs its columns renamed. A later line in `results.csv` is the newer result.
- **Privacy:** the server keeps no files. Your text stays in the browser tab and is sent with each check.
- **The map decides:** the answer is only as good as the list of modules each test covers. A change that no test can notice is shown as a problem.
- **Planning:** a test by hand needs one person and one controller. A flight also needs a pilot, a vehicle and flying hours. Automated tests run at night. The planner tries four orders and keeps the best, so a better plan may exist.
- **Stepped updates:** the app assumes that the older step, such as 26.2 to 26.4, was proven when that version shipped. The second step needs its own update test on the same controller.
- **Limits:** 80 tests, 12 configs, 60 changes, 10 days, 200,000 characters per file. Large releases are checked one after another.
- **Tests:** the carry-over rule and the planner are checked against small cases worked out by hand.
- **Not included:** a connection to a test tracker, a bug tracker or devices, weather, travel time and sign-in.
