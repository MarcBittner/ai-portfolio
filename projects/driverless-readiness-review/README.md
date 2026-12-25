# Driverless Readiness Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://driverless-readiness-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Before new software drives a car with no one in it, someone has to say which road conditions
it can handle, even when simulation and the test track disagree. This app looks for the cause,
records what gets reported, ranks the risks and shows what stays in the operating domain.

**Live demo: [driverless-readiness-review-demo.tanglement.dev](https://driverless-readiness-review-demo.tanglement.dev)**

All scenarios, builds and test results are invented.

![Test results by scenario and test type](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/driverless-readiness-review/docs/main.webp)

## Try it

1. Press **Reset demo data**, then the "Investigate S01" button. The cause says the simulation setup is wrong. Open **Query and rows** under the latency question: simulation assumed 80 ms and the vehicle measures 150 ms.
2. Leave **Outcome** on **pass**, type a **Reason** of at least 15 characters and press **Record outcome**. The app refuses and says why.
3. Change **Outcome** to **fail** and press **Record outcome**. It says **Recorded.**
4. Open **2. Risks**. S01 is first. Under **Mitigation** pick **Remove this condition from the operating domain** and press **Save mitigation**.
5. Open **3. ODD and readout**. Unprotected left turn now says **Restrict**. Press **Write leadership readout**. A line under the note says who wrote it.

## Screens

| Screen | What it does |
|---|---|
| Test results | Pass rates per test type, flags, the investigation and the reported outcome |
| Risks | Ranked open risks with owner and a mitigation to save |
| ODD and readout | Status of each condition, roadmap asks and the note for leadership |

## How the AI is kept honest

A model may write the leadership note. The findings and ranking come from queries and rules.

- **Test setup is checked before software is blamed.** The app compares software build, map and pass rule across the test types, and each test's actuation latency with the vehicle's. A test with unrealistic latency is left out of the software verdict. The limit: the sampling-noise and last-build checks are shown but do not change the suggested outcome.
- **The server refuses a reported pass that the investigation does not suggest.** A difference in build, map or pass rule, a failure in a test that counts, or too few runs each block it. The limit: a reported fail or inconclusive is not checked against the results.
- **Each investigation step shows its query and rows.** The limit: some findings also use values the query does not select, such as a scenario's required pass rate. The data is invented, and the query shows placeholders, not the values filled in.
- **Code checks the model's note.** It must name each P1 scenario, use no digit string missing from the facts, and avoid phrases such as "is safe" or "is ready". A note that fails these checks is replaced by a fixed template. The limit: "is totally safe", a double space and numbers written as words pass.

![The investigation of one scenario](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/driverless-readiness-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> N[analysis.py: investigation, rules, risks]
  N --> D[(SQLite file rebuilt at start)]
  A --> D
  A --> W[brief.py: note and checks]
  W -.optional.-> M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, uvicorn |
| Data | SQLite from the standard library |
| Page | HTML, CSS and plain JavaScript |
| Model | Optional endpoint at `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder. Without `LLM_GATEWAY_URL` the note comes from the template.

```bash
pip install -e ".[dev]"
pytest
uvicorn readiness.app:app --port 8080
```

Then open http://localhost:8080. The API description is at `/docs`.

## Technical details

- **Score:** severity times exposure, doubled when the check against the last build flags a regression. P1 is 15 or more.
- **Data:** rebuilt from invented data on start and on **Reset demo data**. Visitors share it. `READINESS_DB` sets the database file.
- **Model request:** the build, condition counts and open risks, with fixed instructions. It sends no API key and no model name. A header carries the client address the server sees.
- **Tests:** investigation causes, scope gaps and regressions, refused outcomes, risk order, domain status and the note checks.
- **Not included:** sign-in, import of real test logs, the simulation itself.
