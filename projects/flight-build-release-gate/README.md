# Flight build release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flight-build-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Teams that build radios for satellites, drones and launch vehicles must decide whether a new
software build may go on the flight hardware. This page shows each program's next build, what
blocks it and the release history.

**Live demo: [flight-build-release-gate-demo.tanglement.dev](https://flight-build-release-gate-demo.tanglement.dev)**

All programs, builds and logs are invented.

![The release gate with a blocked build and its failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-build-release-gate/docs/main.webp)

## Try it

The demo keeps one state for all visitors, so start by resetting it.

1. Press **Reset demo data**. LEO comms payload is blocked, because its test bench has a debug FPGA bitstream loaded.
2. Press **Reapply declared configuration**, then **Run bench tests**. The verdict turns to "Ready".
3. Type your name in **Release approver** and press **Promote to flight unit**. The release record shows who released what.
4. Click the row UAV datalink radio. Under **Pipeline**, the first error line of the bench log is marked, with a likely cause.
5. Click the row LEO comms payload, type a **Rollback reason** and press **Roll back flight unit**. The previous version returns.

## What it does

- **Program table.** Each program with its candidate build, the build on the flight unit, the verdict and what blocks it.
- **Release gate.** Six checks: pipeline stages, bench configuration, bench test evidence, flash memory budget, FPGA timing slack and a rollback image.
- **Bench buttons.** Reapply the declared setup, then record a new test run.
- **Release and rollback.** Promote a ready build, or go back to the previous one.
- **Pipeline.** Each stage with its log, and a suggestion for a failed one whose log has an `ERROR` line.
- **Release record.** The history of actions, also available as plain text.

## Why it is built this way

- **A passing run on the wrong bench does not count.** The evidence check fails if the bench differs from its declared setup, or was fixed after the last run. The limit: only the declared items are compared, and the test counts are stored data, so no test really runs.
- **The server refuses to promote a blocked build.** It also refuses an empty approver name and a build already on the flight unit. The limit: there is no sign-in, so the approver is whatever text is typed.
- **A pipeline step applies the same check code.** `python -m buildgate.cli leo-payload` exits 1 when blocked. The limit: it reads the starting data, not what you changed in the page.
- **A log suggestion points at its line.** The first line containing `ERROR` in a failed stage is matched against a short list of patterns. A failed log without `ERROR` gets no suggestion. The limit: later errors are not shown as suggestions.
- **A rollback needs a name and a reason.** The server rejects one without both. The limit: it goes back one version, and the gate checks do not apply to it.

![A failed bench log with its marked line and cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-build-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Static page] --> A[FastAPI app]
  C[Command line step] --> G[Gate rules]
  A --> G
  G --> D[Program data file]
  A --> S[In-memory board and record]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn and Pydantic |
| Page | One HTML file with its own script, no build step |
| Data | A JSON file of programs, state in memory |
| Tests | pytest |

## Run it

You need Python 3.11 or later. Run these from the repository root.

```bash
cd projects/flight-build-release-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m buildgate.cli launch-telemetry
uvicorn buildgate.app:app
```

Open the address uvicorn prints. A Dockerfile is included.

## Technical details

**Data.** Three programs live in `src/buildgate/programs.json`, each with a declared setup, a bench setup, pipeline logs and test counts. No model is used.

**Privacy.** The page asks for an approver name and a rollback reason. Both are kept in memory, shown to other visitors, and gone after a reset or restart. Type invented text.

**Limits.** The record keeps the last 200 actions. The approver name is limited to 60 characters and the reason to 200. The log patterns match only set wordings, such as `acquisition timeout`, `undefined reference` or `no space`. If that first line matches none, the answer is "No known pattern".

**Tests.** They cover log diagnosis, promote and rollback, some API refusals and the command line exit code.

**Not included.** Real build runners or hardware, sign-in, a database.
