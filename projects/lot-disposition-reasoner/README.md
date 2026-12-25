# Lot disposition reasoner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lot-disposition-reasoner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A chip factory has to decide which batches of wafers can ship. The rules have exceptions, two
of them can disagree, and some measurements are missing. This app decides each batch, shows
why, and says so when it cannot decide.

**Live demo: [lot-disposition-reasoner-demo.tanglement.dev](https://lot-disposition-reasoner-demo.tanglement.dev)**

All data is invented.

![The lot table and the proof for a lot with two rules in conflict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lot-disposition-reasoner/docs/main.webp)

## Try it

1. The page opens on lot L-4105, marked Conflict. Its proof shows rule R4 ordering a hold and rule R5 ordering rework.
2. Press **Check the rule book**. It reports that R4 and R5 can contradict, with an example lot.
3. Press **R4 wins: hold**, then **Check the rule book** again. L-4105 reads Hold and the check says no contradiction is possible.
4. Press the row L-4108. It is on hold and its width (CD) is not measured. Press **Record CD measurement**. It reads Release, and the particle rule is struck out as defeated by R3.
5. Under **Ask the lot data**, set **Lot class** to High reliability and **Decision** to Hold, then press **Run query**. You see the SQL and the count for each chamber with a matching lot.

**Reset** clears the recorded measurement and the added priority.

## What it does

| Part of the page | What it does |
|---|---|
| Lots after etch | Decision for each lot, and the chamber that has drifted |
| Proof | The rules that apply, their facts and what defeats them |
| Rule book check | Looks for two rules that order different actions |
| Excursion and likely cause | Particle monitor charts and failing lots by chamber |
| Ask the lot data | A form that is compiled to SQL |

## Why it is built this way

- **A rule that is itself beaten cannot beat another.** A rule is beaten by a stronger rule that applies and is not beaten in turn. The limit: the order of rules is written in code, and a visitor can only settle R4 against R5.
- **A missing width measurement is unknown, not a pass.** A lot with no measurement and nothing else blocking it reads Needs CD. The limit: width is the one value that may be missing, and the other facts are taken as complete.
- **A solver searches a range of possible lots for clashes.** Z3 looks beyond the lots on screen. The limit: it covers CD 20 to 40 nm, up to 500 particles and up to 48 hours of waiting.
- **Two engines are compared in a test.** The rules run as an answer set program in clingo and again in Z3. The limit: the test samples random lots, so it is evidence and not a proof.
- **SQL is compiled from fixed parts.** Choices come from set lists and values are passed as parameters. The limit: you can ask only what the form offers.

![The rule book check with its result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lot-disposition-reasoner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Invented lots] --> C
  M[Particle monitors] --> E[Excursion test] --> C
  A --> C[clingo reasoner]
  A --> Z[Z3 rule check]
  A --> Q[SQL compiler] --> S[In-memory SQLite]
  C --> Q
  R[Rule list and priorities] --> C
  R --> Z
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Rules | clingo, z3-solver |
| Queries | SQL on in-memory SQLite |
| Page | One HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn lotreason.api:app --port 8080
```

Then open port 8080 on your own computer.

## Technical details

- **State:** the server keeps none. The page sends your measurements and added priority with each request.
- **Excursion:** a chamber is flagged when its five-day mean is more than three standard errors above its baseline.
- **Tests:** they cover the decisions, exceptions, missing data, the contradiction check, the two engines and the SQL compiler.
- **Privacy:** there is no sign-in and nothing you enter is stored by the app.
- **Not included:** free-text questions, rule editing or an ontology import.
