# PHI path build planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phi-path-build-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company that runs health centers for employers has more AI projects than architects. This app follows patient data through each project's design and shows where it goes wrong. Then it works out
which safeguard to build once, and which projects can go live this quarter.

**Live demo: [phi-path-build-planner-demo.tanglement.dev](https://phi-path-build-planner-demo.tanglement.dev)**

All projects, hours and weeks are invented.

![The advice for 14 architect weeks, the projects, and the path of patient data in one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-path-build-planner/docs/screenshot.png)

## Try it

1. Look at **Visit note drafts**. The team's diagram says the last hop carries no patient data. The trace shows the prompt and the answer reaching an outside log with no agreement.
2. Press **Triage notes, Canada**, then **Shared model gateway**. Two findings close and a new one opens: the gateway runs in the US, and this contract keeps data in Canada. Press **Second country for shared parts** and the design is clear.
3. At the top, press **+** beside **Architect weeks this quarter**. At 15 weeks the advice changes to a different build. The yellow text says what changed. Press **−** to go back.
4. Set **Care gap outreach agent** to **Must go live**. The build changes, two other projects drop out, and the page says what your mark costs: 30 hours a week.
5. Press **Write the note** for a text to the steering group. The line above it says whether a model or fixed rules wrote it.

## What it does

| Part | What it does |
|---|---|
| Architect weeks this quarter | The advice for that many weeks, next to what happens if each team fixes its own |
| Projects asking to go live | What was found in each design, the fix, and your own mark: planner decides, must go live or hold |
| Try a safeguard | Changes the selected design and checks it again |
| Design text | Edit a design or paste your own, as YAML |
| Build once, or leave it to each team? | Why each shared safeguard is or is not worth building now, with weeks you can change |
| Note to the steering group | The decisions in plain words, ready to copy |

## How the AI is kept honest

- **The model words the note and decides nothing.** The trace and the plan are ordinary code. It gets project names and plan figures, not the design text.
- **Its note is compared with the plan.** Each project must appear once with the right decision. Digits and most number words must match the plan's own figures. A common phrase that contradicts a decision is refused, and so is a promise of compliance. It does not judge style or reasoning.
- **A refused or missing note is replaced.** Fixed rules write it instead, and the page says why.
- **A fix counts when the changed design passes the same check again.** The check covers six rules, not the whole of HIPAA. It assumes the gateway's removal of identifiers works.
- **Gaps in a design count against it.** If the text does not mention an agreement or an approval, the check assumes there is none. It still believes what the text does state.

![The shared gateway closes two findings and opens a new one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-path-build-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps your changes] --> A[FastAPI, keeps nothing]
  A --> P[Read the design text]
  P --> T[Trace and rules]
  T --> F[Apply fixes, check again]
  F --> K[Best plan for the weeks]
  K --> N[Note]
  N -->|figures only| M[Language model, optional]
  M --> C[Compare with the plan] --> N
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, PyYAML |
| Page | TypeScript, React 18, Vite |
| Model | Optional, a `/v1/chat/completions` address called with httpx |
| Tests | pytest and Vitest |

## Run it

Needs Docker, or Python 3.11 and Node 22.

```bash
docker build -t phi-path-build-planner .
docker run -p 8080:8080 phi-path-build-planner
```

Then open `http://localhost:8080`. For the tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** the server stores no design. Your changes stay in your browser until you press **Reset sample data**. Visitors do not see each other's work.
- **The plan:** it returns the most staff hours a week within the weeks, then uses the fewest weeks. The plan is compared with a full search of every combination in `tests/test_plan.py`.
- **Sample figures:** at 14 weeks, 5 of 7 projects can go live, for 14 weeks of work and 310 staff hours a week.
- **Model:** set `LLM_GATEWAY_URL`, and `LLM_MODEL` or `LLM_API_KEY` if the address needs them.
- **Limits:** up to 12 projects, each with up to 30 parts and 80 flows. Twelve designs of that size took under 10 seconds on half a processor core. A project's weeks do not depend on how many hops one safeguard repairs. Text typed by staff counts as clean unless that person is marked as holding patient data.
- **Not included:** sign-in, reading diagrams or cloud accounts, a schedule by person, and legal advice. Outside the US a finding names a house rule, not the local law.
