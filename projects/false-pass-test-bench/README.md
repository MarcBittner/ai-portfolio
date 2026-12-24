# False pass test bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://false-pass-test-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Teams that test flight software must show that every requirement is proven by a test. A green test
can still prove nothing, because it would also pass on faulty software. This app runs each test on
software broken on purpose, and shows which green results are worth nothing.

**Live demo: [false-pass-test-bench-demo.tanglement.dev](https://false-pass-test-bench-demo.tanglement.dev)**

All requirements, tests and builds are invented. The flight module is a simulator.

![Six green tests, and only one requirement with good evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/false-pass-test-bench/docs/screenshot.png)

## Try it

1. The page opens with **6 of 6 tests pass on build 4.2.0. Only 1 of 7 requirements has good evidence.** Press **Open SYS-201**. Its test looks at data that is 50 ms and 250 ms old. The limit is 100 ms, and nobody looks near it.
2. Press **Add the missing checks**, then **Run on all systems**. The test now catches all 6 broken systems. It also fails on the build: a real defect the green result was hiding.
3. Press **Write defect report**. The script shrinks to the three steps that still show the fault, with observed and expected results.
4. Press **Back to the matrix**, then **Add all missing checks**. The build turns out to break SYS-102, SYS-201 and SYS-203.
5. Set **Build under test** to `4.2.1`. Every old result stops counting. Press **Run all tests**: the three defects are gone, and SYS-202 is newly broken. Build `4.2.2` passes everything.

## Screens

| Screen | What it does |
|---|---|
| Trace matrix | Each requirement with its tests, the result on the build, the broken systems caught, and what the result is worth |
| Requirement | Edit the text or the script, run it on every system, and open any system to see what the bench saw |
| Defect report | The shortest failing steps, observed and expected behaviour, ready to copy or download |
| Try your own requirement | Reads a "shall" sentence, or says why it cannot be tested |

The matrix downloads as CSV and as JUnit XML. **Save workspace** and **Open workspace** move work as one file.

## Why it is built this way

- **A test is tried in both directions.** It must fail on every system that breaks the requirement, and pass on three that meet it: typical, as fast as allowed, as slow as allowed. TC-301 demands a takeover at exactly 260 ms where 250 to 300 is allowed, so it is marked **Test is wrong**.
- **The broken systems come from the requirement's own words.** Change 100 ms to 80 ms and the limits move. Remove "consecutive" and the counting rule turns round.
- **A failure is sorted before anyone files it.** If correct systems fail the test too, the test is at fault. A defect report is refused until they pass.
- **Written checks are kept only if they work.** Each one is run first, and is added only when it catches a broken system the test missed.
- **A result belongs to one text, one script and one build.** Change any of them and the row says **Run again**. Each CSV row carries an evidence id made from those three.

![The test that hid a defect, the broken systems it now catches, and the defect report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/false-pass-test-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: React, keeps the workspace] -->|requirements, scripts, build| A[FastAPI]
  C[Command line for CI] --> J
  A --> J[Judge]
  R[Requirement reader] --> S[Builds, correct and broken systems]
  S --> J
  P[Script interpreter] --> J
  M[Flight module simulator] --> P
  J --> W[Missing checks]
  J --> D[Defect report]
  J --> X[CSV and JUnit XML]
```

## Stack

| Layer | Choice |
|---|---|
| Simulator, judge and API | Python 3.11, FastAPI, Pydantic |
| Front end | React 19, TypeScript, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Docker, or Python 3.11 and Node 22.

```bash
docker build -t false-pass-test-bench .
docker run -p 8080:8080 false-pass-test-bench
```

Tests, and the same check for CI, from this folder:

```bash
pip install -e ".[dev]" && pytest -q
(cd web && npm ci && npm test)
python -m falsepass workspace.json --build 4.2.1 --junit results.xml
```

The last command reads a saved workspace. It exits with 1 while any requirement lacks good evidence.

## Technical details

- **Privacy:** the server keeps nothing between requests. The workspace lives in the visitor's browser, so a restart loses nothing.
- **Scripts:** plain Python in a small subset: bench calls, `assert`, `for` and whole-number arithmetic. The server never executes visitor code as Python. The tests check that Python itself gives the same results on the sample scripts.
- **Simulator:** three partitions in a 20 ms frame, a health monitor, message ports, a queue and a standby channel, in 1 ms steps.
- **Requirements read:** window overrun, missed deadlines, restart time, message age, queue depth and standby takeover.
- **Limits:** 40 requirements, 60 tests, 8,000 characters per script, 60 seconds of simulated time per test, and a cap on the work in one request.
- **What good evidence means here:** the test catches 3 to 6 listed faults, one at a time. A fault outside the list, or two at once, can still slip through.
- **Not included:** real hardware, structural coverage, review sign-off and links from requirements to design or code. It claims no compliance with a standard.
