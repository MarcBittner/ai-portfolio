# Multicloud cell provisioning planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multicloud-cell-provisioning-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team changing clusters on three clouds needs to know what a change will do before
it runs. This app compares the change with the current state, flags risks, proposes a safer
rollout and asks for a named approver before a simulated apply.

**Live demo: [multicloud-cell-provisioning-planner.demo.tanglement.ai](https://multicloud-cell-provisioning-planner.demo.tanglement.ai)**

The fleet is invented and nothing real is changed.

![Change preview for the December release train](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-cell-provisioning-planner/docs/main.webp)

## Try it

1. The page opens with **December release train** analyzed. You see each cell's changes, its vCPU against quota, and the traffic each wave touches against a 30% cap.
2. Open **Findings**. Five risks are listed, each with evidence and a fix. **Explain with model** words one of them.
3. Open **Approve and apply**. Press **Apply as requested**: it is blocked. Type an approver name, tick the box and press **Approve and apply proposed plan**. The simulated audit trail appears.
4. Press **Ingress bump, everywhere at once**, then **Analyze**. One wave would change all traffic, so four findings block it.
5. Press **Small capacity nudge**, then **Analyze**, then open **Findings**. It reports no action.

## What it does

| Part | What it does |
|---|---|
| Change preview | A per-cell diff, vCPU against quota, traffic per wave |
| Findings | Six kinds of risk: quota, cloud setting, version jump, manual fix, failover pair, traffic cap |
| Approve and apply | Blocks the change as requested when it has findings; applies the proposed plan |
| Bring your change | Reviews a YAML document you paste |
| Eval | Scores the checks against three scenarios with stored answers |

## How the AI is kept honest

- **Code raises the findings.** The model only words a summary or a finding. Its reply is dropped if it is long or has a run of digits that the facts lack. Wrong words with right digits, or numbers spelled out, pass.
- **The proposed plan is checked again.** It can be applied only if the checks find nothing in it. The limit is the six rules listed above.
- **Each fix is tried on a copy.** The page labels it verified only if the finding clears and no new one appears. The check covers these rules, not whether the change will work.
- **Apply needs a name and the plan hash.** An empty name, one of only spaces, or a stale hash is refused. The name is free text, not a sign-in. The hash covers the changes and waves, not cell state or policy.
- **Findings block the requested change.** A change with findings is not applied as requested; the request fails instead.

![Blocked request and the proposed plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-cell-provisioning-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI api.py]
  A --> E[engine.py: review, apply]
  E --> M[model.py: parse, diff]
  E --> C[checks.py]
  E --> F[fixes.py]
  A -->|optional| L[llm.py]
  L --> G[Chat completions server]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn, PyYAML |
| Page | One static HTML file with inline scripts |
| Data | YAML scenarios in `src/cellplan/scenarios/`, no database |
| AI | Optional chat completions server |
| Tests | pytest, Ruff, and the offline eval |

## Run it

Needs Python 3.11 or newer. From the repository root:

```bash
cd projects/multicloud-cell-provisioning-planner
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
python -m cellplan.evaluate
uvicorn cellplan.api:app --port 8041
```

Then open http://127.0.0.1:8041. The eval rewrites `eval-report.md`. Set `LLM_GATEWAY_URL` first for model notes.

## Technical details

- **Sequencing:** after a failover pair or traffic cap finding, waves are rebuilt. Non-production cells go together first. The result is checked again.
- **Fixes:** fewer nodes in the largest pool for quota, a supported cloud setting, one minor version or no downgrade, or dropping the change to a manual value. A fix can fail to verify, and a quota excess that pool cannot absorb rejects the review.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. It sends a system prompt, the facts, a length limit and an `x-visitor-id` header taken from `x-forwarded-for` or the client address. The page asks for a summary whenever it analyzes.
- **Fallback:** with no server, a lasting HTTP error or a reply that fails the check, a template is shown with a label. Some malformed replies are not handled.
- **Input:** YAML. Many bad documents get 422 with a message; some shapes, such as node pools written as a list, get 500.
- **Audit:** entries are chained with SHA-256 and returned to the page, not stored.
- **Limits:** quota and cloud rules use small built-in tables. Health gates and applies are simulated.
