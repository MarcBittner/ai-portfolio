# WiFi fix experiment desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wifi-fix-experiment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support app tests ways to fix home WiFi. It reports a win when the subscriber taps "fixed", but some of
them call again two days later. This desk waits for those calls, then tells the engineering manager which tests
to ship, stop, repair or keep running, and when a rollout has to go back.

**Live demo: [wifi-fix-experiment-desk-demo.tanglement.dev](https://wifi-fix-experiment-desk-demo.tanglement.dev)**

The tests, providers, developers and homes are invented.

![Five tests with the app's own result, the first-time fixes and the call for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wifi-fix-experiment-desk/docs/screenshot.png)

## Try it

1. Read the dark box. The app's own numbers would ship 4 of 5 tests, and one is ready. Press **Open the win that is not one**. Restarting the router first gains 15.0 points of "fixed" taps and no first-time fixes. The curve shows the calls coming back by day 6.
2. Press **1 day**. Now nobody waits for the second call, and the yellow line says that the restart test would ship. Press **7 days** to go back.
3. Open **Check for an outage first**. Homes are missing from the new version, so the call is "Repair first". Press **Leave out app version 6.2**. The call is now "Ship".
4. Under it, press **Sign off the release**. It is refused. Tick the switch-off, type a name under **Who watches the first two days** and press it again.
5. Press **Fill in a bad first stage**. The page says **Roll back now.** and shows the line that was crossed. **Write the Monday note** puts the calls in one text.

## What it does

| Part | What it does |
|---|---|
| The tests | Taps against first-time fixes, the likely range, the call and its reason |
| Homes that asked for help again | Repeat contacts day by day, both versions |
| By provider | The same comparison for each provider, with "keep out" where it does harm |
| Rules of this test | Smallest gain worth shipping, planned split, last day |
| See the homes behind these numbers | The sessions, and the log as CSV |
| Release check | Four conditions, then the number of homes asking again that sends each stage back |
| Judge your own test | Paste or open a session log |

## Why it is built this way

- **A tap is not a fix.** A home counts when it tapped "fixed" and had no call, second session or technician within the days you set. Homes younger than that are left out. The limit: a subscriber who gives up in silence after the tap counts as fixed.
- **You may look each Monday.** The range is wider than usual, because repeated looks turn luck into results. A test simulates 12 weekly looks at two equal versions: the usual check calls one of them better in over 12% of runs, this one in under 5%. The limit: a clear result takes more homes.
- **Missing homes stop the call.** When the split is further off than chance allows (less than 1 in 1,000), no gain in first-time fixes is shown. The page names the app version or provider behind it. The limit: it can name only one.
- **A test may ship in one place and not in another.** Each provider is judged alone with a stricter range. Where the test does harm it is kept out, and the call is about the other providers. The limit: a small provider can hide harm until enough homes are in.
- **A rollout has its line before it starts.** Homes that ask again within a day show long before first-time fixes. If they do so as often as in the test, a stage reaches the line in at most 1 of 100 cases. The limit: the rate from the test is taken as exact, and with few homes only a large rise is caught.

![The outage test after its repair, with the release signed and the first stage sent back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wifi-fix-experiment-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Session log] --> I[io.ts: reads the log, writes the reasons]
  I --> E[engine.ts: homes, ranges, calls, rollback line]
  E --> P[React page]
  S[FastAPI] -->|built files| P
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/wifi-fix-experiment-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn fixdesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the log is read in your browser. Changes stay in this tab, for at most two days. A very large log is gone after a reload.
- **Statistics:** the range is a normal-mixture confidence sequence, averaged inside providers. The split check is a chi-square test. The rollback line is an exact binomial tail.
- **Data:** the sample has fixed counts in a shuffled order, and ends on the day you open it.
- **Limits:** 100,000 sessions and 12 MB per log, five logs of your own, 1 to 14 days of waiting. Two versions per test.
- **Dates:** a time without a zone is read as UTC.
- **Not included:** flag service, data warehouse, sign-in.
