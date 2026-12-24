# Release Gate Rule Replay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-gate-rule-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-20232a?logo=react)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A quality leader wants one release gate for seven care teams. Too loose, and defects reach patients.
Too strict, and teams wait for noise and learn to wave red tests through. This app replays a gate rule
over the releases of last quarter, and shows what it would have stopped and what it would have cost.

**Live demo: [release-gate-rule-replay-demo.tanglement.dev](https://release-gate-rule-replay-demo.tanglement.dev)**

All teams, releases, tests and defects are invented.

![Seven teams by twelve weeks, each release marked with what the rule would have done](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-gate-rule-replay/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The rule **Hold every red or rerun** stops 4 of 11 escaped defects, but holds 15 of 52 good releases.
2. Press **Excuse noisy tests**. Now 11 good releases are held, and one more defect gets through. Press the red cross of Scheduling: the double booking was red first, in a test that had needed a rerun in 4 of 6 earlier releases.
3. Press **Also ask for proof**. All 3 Sev 1 defects are stopped, but 20 good releases are held. Then press **Find the best setting** and read how the setting chosen on the early weeks did later: 1 of 4.
4. Press **Excuse noisy tests** again and go to **Where the engineer days should go**. Three repairs use the 10 days. Change **Engineer days to spend** to 12 and a fourth joins.
5. Press **Replay with these repairs**. The rule now stops 7 defects and holds 3 good releases.

## What it does

| Part | What it does |
|---|---|
| The gate rule | Three ready rules, or each part set by hand |
| Every release of the quarter, replayed | A mark per release with its test results, a gate switch and advice per team |
| Waiting this week | Hold or go for releases that are not out yet, with the reason, and a warning when a go has no test behind it |
| How each defect got past us | One of five ways, such as red and shipped, or green on a rerun |
| Where the engineer days should go | The set of test repairs worth most for the days there are |
| Your own quarter | Three CSV exports to edit, paste or open, and a note to copy |

## Why it is built this way

- **A rerun is judged by what was known that day.** The rule counts the reruns a test needed in earlier releases, and wants five earlier runs before it calls a test noisy. A rerun that turned out to be a real defect stops counting as noise from the day it was found.
- **A hold must be for the right reason.** A defect counts as stopped when the rule held the release over a test on the same flow. A hold for another flow is only a cost. Held means somebody would have looked, not found it.
- **The best setting is tested on later weeks.** It is easy to fit a rule to 11 defects. The page picks one on the first two thirds of the releases and shows how it does on the rest. One split of one quarter is a warning, not a proof.
- **Repairs are weighed together.** Up to 12 repairs are compared in every combination that fits the days, and each team turns the gate on only where it pays. This is a best case: a repaired test is assumed to catch the defect it missed.
- **The value of a hold is yours to set.** The hours one hold costs and the extra weight of a Sev 1 are fields. The 6 and 80 hours in the sample are invented.

![The repairs chosen for the engineer days, with the hours each one adds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-gate-rule-replay/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: React page keeps the exports and the rule] -->|exports, rule, days| A[FastAPI]
  A --> T[Read and check the CSV]
  T --> R[Replay by release and flow]
  R --> P[Repair plan]
  R --> S[Best setting and later weeks]
  P -->|marks, advice, note| B
  S --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, Vite |
| API | Python, FastAPI, Pydantic |
| Plan | NumPy |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t release-gate-rule-replay .
docker run -p 8080:8080 release-gate-rule-replay
```

Then open http://localhost:8080. The tests need Python 3.11 and Node 22:

```bash
pip install -e ".[dev]"
pytest
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** the server keeps no rows. Each call brings the exports, and the page stores them in that browser, so a restart of the server does not lose them.
- **Limits:** 400 releases, 8000 results and 200 escaped defects, 2 MB per call. A bad row is refused with its line.
- **Data:** one result per test and release, and one flow per test. A defect is tied to the release that brought it by the export.
- **Hours:** the hours in the defect export, plus the extra for a Sev 1, less the hours of every hold.
- **Not included:** a live connection to a test management tool or a pipeline, sign-in, performance results, and any AI model.
