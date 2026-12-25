# Prior authorization change gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prior-auth-change-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health plan's engineers use AI coding tools on the code that decides whether care is approved.
A change can look right and still deny care to a member who qualifies. This app sorts proposed
changes by what they can harm, runs a check on each, and shows what a review policy costs.

**Live demo: [prior-auth-change-gate.demo.tanglement.ai](https://prior-auth-change-gate.demo.tanglement.ai)**

All members, code changes and review history are invented.

![A blocked change with its diff and the cases that now fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prior-auth-change-gate/docs/main.webp)

## Try it

1. Choose PA-412, "Simplify the six-week therapy rule", and press **Run required checks**. It is blocked. Member M-1001, at exactly six weeks, goes from approve to deny, and the forecast denial rate rises from 38.4% to 43.5%.
2. Choose PA-420, "Log the full request to help debugging", and run the checks. It is blocked because the log now holds the member ID, name and date of birth.
3. Choose PA-421, "Tidy up the decision rule", and run the checks. It passes, and the forecast shows 0 answers changed.
4. Under **Is the review policy worth its hours?**, untick **Golden cases on decision and code changes**. In the "Your policy" row, **Defects escaped** goes from 4 to 12 and the decision note changes.
5. Tick it again and set **Person reviews changes over** to 0. **Review hours** goes up.

## What it does

| Part | What it does |
|---|---|
| Waiting to merge | Six invented changes, each tagged by review level, with its reason and diff |
| Run required checks | Golden cases for decision and code changes, an identifier scan for the logging change, a render check for the letter |
| Release-day forecast | For decision changes, runs old and new code over 2,000 seeded sample requests |
| Review policy | Replays your settings over 120 invented past changes, beside three fixed policies |
| Decision note | A text summary of the chosen policy and its cost |

## Why it is built this way

- **Review level follows harm, not size.** A change that touches decisions, code mapping or member data is tagged "Always verify". Limit: each change carries a hand-written list of what it touches.
- **Decision and code changes are checked against hand-checked answers.** The table shows the answer now and with the change. Limit: a fault that no golden case reaches passes, and the logging and letter checks run only the proposed function.
- **The code lookup is checked in one process.** The cases share one cache, so a lookup that forgets the model year gives a wrong answer. Limit: it shows because the cases repeat a diagnosis code across two years.
- **The policy replay states its assumptions.** The page lists what each check is assumed to find. Limit: these rates are not measured, so the hours and defect counts are an argument, not evidence.

![The review policy table and the decision note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prior-auth-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  L[List of proposed changes] --> T[Review level from what it touches]
  L --> C[Checks run the proposed functions]
  G[Hand-checked golden cases] --> C
  S[Seeded sample requests] --> F[Release-day forecast]
  L --> F
  C --> V[Blocked or passed]
  H[Seeded past changes] --> P[Policy replay and note]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Page | One HTML file, no build step |
| Data | Cases and history defined or generated in code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn authgate.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **The diff** on screen is built from the source of the current and proposed functions in `src/authgate/logic.py`.
- **Identifier scan:** it runs the proposed function on one golden request and searches the log text for that member ID, name and date of birth. A reformatted or partial identifier would pass.
- **Letter check:** it renders the new letter for approve, deny and pend. It does not judge the wording.
- **Replay assumptions:** a golden case or scan finds each defect in its area. The chance that a person finds a defect is set at 70% for changes up to 150 lines and 35% for longer ones, drawn once per defect from a fixed seed. A golden check takes 5 minutes, a scan 2 and a person 45.
- **Verdict only:** the app reports blocked or passed. It is not connected to a repository, so it does not stop a real merge.
- **Privacy:** there is no sign-in and no stored state.
- **Tests:** they cover which changes are blocked, the six-week boundary, the cached lookup, the log scan and the replay totals.
- **Not included:** a connection to a coding tool, and real clinical policy. The therapy and code rules are simplified examples.
