# Support automation lab for 911 centers

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company serving 911 centers gets support tickets every day, and staff repeat the same
fixes. This app ranks the routine work by hours, tests an agent on past tickets, and lets
it ship only when the test passes.

There is no hosted demo; run it on your own machine. The centers, tickets and numbers are invented.

![A failed shadow test showing unsafe actions and a blocked release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/psap-ops-automation-lab/docs/main.webp)

## Try it

1. Press **Reset demo**, then **Run shadow test** with no guards ticked. You see 18 unsafe actions, 52% agreement and 3.1 hours saved, and **Ship this automation** is disabled.
2. Tick the three boxes under **Safety guards** and run the test again. Unsafe actions drop to 0, agreement is 96% and 5.7 hours are saved.
3. Press **Ship this automation**. A release appears under **4. What shipped, in plain words**.
4. In the ticket table, press T-101, then **Ask the model about this ticket**. With a working model gateway you see its proposal and the action taken. Without one the rules answer.

## What it does

| Part | What it does |
|---|---|
| Find the target | Five kinds of work, ranked by hours of routine work a week |
| State the hypothesis, then test it | An hours goal, three safety guards and a replay of past tickets |
| Decide: ship or not | The gate's checks, each replayed ticket and the agent's steps |
| What shipped, in plain words | A short summary of shipped releases |

## How the AI is kept honest

The batch test uses rules only. A model looks at one ticket at a time, when asked.

- **The gate decides before anything ships.** It needs no unsafe action, at least 90% agreement with what a person did, and the hours goal, after rounding to one decimal place. The limit: unsafe means three listed cases, and the caller sets the goal.
- **The server runs the test again on a ship request.** The disabled button is not the control. The limit: there is no sign-in, so a caller can ship a passing setup.
- **The model can make an action more careful, not less.** If it proposes a different action, the guarded rules win unless it hands the ticket to a person. The limit: the rules can be wrong, as T-101 shows.
- **Some claims of finished work are replaced.** A short list of words such as fixed or resolved is checked. The limit: other wording passes, including a claim that something should be fixed.

![One ticket with the agent's steps and the model's proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/psap-ops-automation-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> R[Rules and guards]
  R --> T[Past tickets]
  A --> G[Ship gate]
  A -.->|one ticket| M[LLM gateway]
  M --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | React 18, TypeScript, Vite |
| Model | Optional, through an LLM gateway |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 18 or newer.

```bash
cd projects/psap-ops-automation-lab
pip install -e ".[dev]"
pytest
cd web
npm ci
npm test
npm run build
cd ..
uvicorn opslab.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to ask a model.

## Technical details

- **Data:** four weeks of tickets built from a fixed seed.
- **Guards:** live calls are found by a few set phrases. The other guards read the center record.
- **Privacy:** the model gateway gets an invented ticket, its center name and record, the action list and the visitor's network address.
- **Releases:** up to 20 are kept in memory and shared by visitors.
- **Not included:** sign-in, a real ticket system and real actions on any account.
