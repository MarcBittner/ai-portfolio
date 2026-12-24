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
software broken on purpose, and shows which green results are worth little.

**Live demo: [false-pass-test-bench-demo.tanglement.dev](https://false-pass-test-bench-demo.tanglement.dev)**

All requirements, tests and builds are invented. The flight module is a simulator.

![Six green tests, and only one requirement with good evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/false-pass-test-bench/docs/screenshot.png)

## Try it

1. The page opens with 6 of 6 tests passed on build 4.2.0, and good evidence for only 1 of 7 requirements. Press the blue **Open** button for `SYS-201`. Its test looks at data 50 ms and 250 ms old. The limit is 100 ms, and nobody looks near it.
2. Press **Add the missing checks**, then **Run on all systems**. The test now catches all 6 broken systems. It also fails on the build: a defect the green result hid.
3. Press **Write defect report**. The script shrinks to the three steps that still show the fault.
4. Press **Back to the matrix**, then **Add all missing checks**. The build turns out to break SYS-102, SYS-201 and SYS-203.
5. Set **Build under test** to `4.2.1`. Old results stop counting. Press **Run all tests**: the three defects are gone, and SYS-202 is newly broken. Build `4.2.2` passes all 7 tests.

## Screens

| Screen | What it does |
|---|---|
| Trace matrix | The tests of each requirement, the broken systems they catch, and what the result is worth |
| Requirement | Edit the text or script, run it, and see what the bench saw |
| Defect report | The shortest failing steps, observed and expected behaviour, ready to copy or download |
| Add requirement | Reads a "shall" sentence, or says what stops it from being tested |

The matrix downloads as CSV and as JUnit XML. **Save workspace** and **Open workspace** move work as one file.

## Why it is built this way

- **A test is tried in both directions.** It must fail on the listed broken systems, and pass on three that meet the requirement: typical, fastest and slowest allowed. TC-301 demands a takeover at exactly 260 ms where 250 to 300 is allowed, so it is marked **Test is wrong**. The limit: a fault outside the list can slip through.
- **The broken systems come from the requirement's own words.** Change 100 ms to 80 ms and the limits move. Remove "consecutive" and the counting rule turns round. A number it has no use for is refused, with the reason. The limit: it reads six kinds of sentence. **Read as** shows how it understood yours.
- **A failure is sorted before a defect is filed.** If a system that meets the requirement fails the test too, the test is at fault, and no defect report is written. The limit: a wrong reading gives a wrong verdict.
- **Written checks are kept only if they work.** Each is run first, and added only when it catches a fault the test missed. The limit: it covers only the listed faults.
- **A result belongs to one text, one script and one build.** Change one and the row says **Run again**. The CSV carries an evidence id made from those three. The limit: the id is not a signature.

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

Tests, and the check for CI:

```bash
pip install -e ".[dev]" && pytest -q
python -m falsepass workspace.json --build 4.2.1 --junit results.xml
cd web && npm ci && npm test
```

The `falsepass` command reads the file from **Save workspace**. It exits with 1 while a requirement lacks good evidence.

## Technical details

- **Privacy:** the server keeps nothing between requests. Work lives in the visitor's browser and survives a restart.
- **Scripts:** a small subset of Python: bench calls, `assert`, `for` and whole-number arithmetic. The server does not execute them as Python. Python gives the same results on the sample scripts, by test.
- **Requirements read:** window overrun, missed deadlines, restart time, message age, queue depth and standby takeover.
- **Limits:** 40 requirements, 60 tests, 8,000 characters per script, 60 seconds of simulated time per test; a cap on the work in one request.
- **What good evidence means here:** the test catches 3 to 6 listed faults, one at a time. Two at once are not tried.
- **Not included:** real hardware, structural coverage, review sign-off, links to design or code. No compliance with a standard is claimed.
