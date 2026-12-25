# From a written spec to a plan for coding agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://spec-to-agent-task-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For a team that hands parts of a product to coding agents. Two agents can collide on one file or
build on work that does not exist yet. This app turns a spec into an ordered plan and checks the
plan before any agent would start.

**Live demo: [spec-to-agent-task-planner.demo.tanglement.ai](https://spec-to-agent-task-planner.demo.tanglement.ai)**

All specs and files are invented, and starting the agents is simulated.

![A written spec and the verified plan beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spec-to-agent-task-planner/docs/main.webp)

## Try it

1. With the CSV export case selected, press **Run it**. You get four tasks in two waves. Press **Start the agents (simulated)**.
2. Choose **Add a status column to orders** and press **Run it**. The migration goes to a human, with a review step before merge.
3. Choose **Two features edit the same router** and press **Run it**. The two tasks run one after the other.
4. Choose **A spec that depends on itself**, then **A requirement nobody can test**, running each. No change is proposed.
5. Under Bad proposals, press each button. Each wrong plan is rejected with the reason.

## What it does

| Part | What happens |
|---|---|
| Cases | Five written specs with files, needs and acceptance lines |
| Run it | Code checks the plan |
| Ask the model first | For a spec that can be planned, a model proposes the split |
| Bad proposals | Six hand-made wrong plans |
| Audit | Approvals and rejections |
| Eval | The cases and bad plans judged again, with no model |

## How the AI is kept honest

- **A model plan is checked before it is shown as the plan.** It is checked for missing requirements, cycles, files outside the requirements and skipped needs, though not in every arrangement. The checks do not judge whether the split is a good one.
- **Shared files force an order.** Two tasks listing the same file must run one after the other. Paths are compared as text, and edits an agent makes outside its list are not seen.
- **Migrations and infrastructure go to a human.** A plan that gives a file under `migrations/` or `infra/` to a coding agent is rejected. Other risky paths are not on the list.
- **A spec that cannot be checked gets no plan.** A circular spec or a requirement with an empty acceptance line stops before planning. A vague acceptance line passes.

![The plan for the status column with the migration given to a human](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spec-to-agent-task-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Rule based split]
  A -.->|spec text| M[Language model gateway]
  R --> V[Plan checks]
  M -.->|proposal| V
  V --> P[Waves and plan]
  P --> H[Human approves]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, pydantic, uvicorn |
| State | In memory |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest
export PYTHONPATH=src
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to the base address of an OpenAI-compatible gateway that needs no model name or key.

## Technical details

- **Cases:** the specs are fixed. You cannot paste your own.
- **Waves:** each task is placed in the first wave after the tasks it depends on.
- **State:** restarting the server clears the audit list. All visitors share it.
- **Eval:** the cases were written for this app, so it tests the rules, not accuracy on real specs.
- **Not included:** starting real agents, reading a repository and sign-in.
- **Known fault:** some model replies of the wrong shape make the request fail with a server error.
