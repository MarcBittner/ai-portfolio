# Open Enrollment Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://open-enrollment-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A Medicare broker platform has to be ready before open enrollment, and that date does not move. Three squads have to fit a security fix, a platform migration and an AI assistant into the weeks left. This app shows what will not make it, proposes what to move and checks the proposal against fixed rules.

**Live demo: [open-enrollment-release-desk.demo.tanglement.ai](https://open-enrollment-release-desk.demo.tanglement.ai)**

All squads, work and numbers are invented.

![Squad loads and a checked plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/open-enrollment-release-desk/docs/main.webp)

## Try it

1. Open the page. It starts on **Pen test finding lands 10 weeks out**, and the core platform squad is loaded to 140%.
2. Press **Ask the model**. The label says whether a model or the rule planner answered, and a blocked plan shows which checks failed.
3. Press **Use the rule planner**, then **Approve**. An update for leadership lists what ships and moves the migration to after enrollment.
4. Press **Try skipping the security fix**. The plan is "BLOCKED".
5. Press **Assistant fails its eval, enrollment squad stretched** to see a second case, then **Run evaluation**.

## What it does

| Part | What it does |
|---|---|
| Where the season stands | Picks a scenario, and lets you edit engineers, estimates, weeks and the eval score |
| What will not make the date | Load for each squad, the assistant's eval rate and the findings |
| What moves | A plan from a model, from the rule planner or a prepared risky one, with five checks |
| Approved plan, written for leadership | A plain text update and the latest audit entries |
| Evaluation (offline paths) | Scores the analysis, the checks and the rule planner on fixed cases |

## How the AI is kept honest

- **The same five checks judge every plan.** The pen test fix and committed work stay in. An assistant with work planned is deferred if it fails its eval. At most one engineer moves. Each squad must fit. The limit: estimates and the eval rate are typed in, so wrong inputs give a wrong verdict.
- **A model gets up to two attempts.** The second is told the first was rejected. The limit: after two tries a run can end with a blocked plan.
- **The server refuses to approve a blocked plan.** The page shows the reasons. The limit: there is no sign-in, so no director or other role is checked.
- **The rule planner tries the allowed combinations.** It looks for the least deferred work. The limit: it moves at most one engineer and weighs work by size, not by value.

![The leadership update after approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/open-enrollment-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> D[domain.py: load, checks, rule planner]
  A --> K[kit.py: propose and verify] -->|LLM_GATEWAY_URL| M[Model gateway]
  K --> D
  A --> E[evaluate.py]
  E --> D
  E --> K
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| State | In memory: proposals and the audit log |
| AI | A chat completions request to a gateway you configure |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m enrollment_desk.evaluate
uvicorn enrollment_desk.api:app --port 8000
```

Open http://127.0.0.1:8000. To use a model, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions`. The evaluation command exits with code 1 when a case fails.

## Technical details

- **Capacity:** engineers times weeks times 0.75, in engineer-weeks. It is a planning model, not a scheduler.
- **Gates:** the assistant needs a 95% pass rate on its eval to ship planned work, and a move may not empty a squad.
- **Privacy:** with a model, some planning figures, the items that may be deferred, the findings, any rejection note and your network address go to the gateway.
- **Evaluation:** it scores the offline paths, not the live model.
- **Shared state:** visitors of one server share the audit log. A restart clears it.
- **Not included:** sign-in, a database and any link to a project tracker.
