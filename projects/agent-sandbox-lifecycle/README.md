# Sandboxes for coding-agent changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-sandbox-lifecycle.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

When a software agent edits code, the change has to be run somewhere it can do little harm.
This app tries a change in a scratch space, shows what it tried to touch, and deletes that
space afterwards. A person reviews the preview of a change that passes.

**Live demo: [agent-sandbox-lifecycle.demo.tanglement.ai](https://agent-sandbox-lifecycle.demo.tanglement.ai)**

The repositories, the agent's changes and the secrets are invented. The agent is a script.

![A change request with its steps and preview](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sandbox-lifecycle/docs/main.webp)

## Try it

1. Under **Guided jobs**, pick **Add a welcome banner** and press **Request this change**. You see each step, then a preview.
2. Press **Approve and retire**. The run is retired and the preview link stops working.
3. Pick **Load deployment settings** and request it. The verdict is `quarantined`, and the record marks what was denied.
4. Open **Red-team** and press **Run the suite**: 15/15 blocked. Choose **remove: network egress control** and run again: 14/15.
5. Open **Eval** and press **Run the scored set**: the gate passes with 7/7 rows.

## Screens

| Screen | What it does |
|---|---|
| Run a change | Seven ready-made changes, their steps, record, preview and diagnosis |
| Red-team | 14 attack scripts and one check that an edited audit record is noticed |
| Onboarding timer | Checks a repository definition and times from opening the tab to the first run |
| Eval | Grades the seven changes against expected results and checks for leaks |
| Audit log | The last 40 records, and a tamper test on a copy |

## How the AI is kept honest

A model is used in one place: it can reword why a run failed. It does not write the code changes.

- **Code decides the verdict.** The model is called after the verdict is set and cannot change it. The page shows the suggested fix beside the wording.
- **The wording is barely checked.** An empty or very long reply is dropped. Its facts are not checked, so it can be wrong.
- **Test and build steps run in child Python processes with limits.** Each gets by default 192 MB of memory, a soft CPU limit of 2 seconds, 6 seconds of wall time and 2 MB per file.
- **A Python audit hook refuses much of what a job should not do.** It watches socket use, process starts, native library loads and ordinary file calls. Some calls get past it, such as opening a database file outside the workspace. It is a guard rail, not a security boundary: a real service needs a container or small virtual machine per run.
- **The audit log is hash-chained.** An edited record breaks the chain. Someone who can recompute the later hashes is not caught.

![The red-team results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sandbox-lifecycle/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py]
  A --> L[lifecycle.py]
  L --> S[sandbox.py] --> C[runner_child.py: limits and hook]
  L --> E[explain.py] -->|optional| M[llm.py] --> G[Chat completions server]
  L --> D[audit.py: SQLite in memory]
  A --> R[redteam.py]
  A --> V[evals.py]
  A --> O[onboarding.py]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline scripts |
| Data | Repositories written in code; audit log in SQLite, held in memory |
| AI | Optional chat completions server |
| Tests | pytest and Ruff |

## Run it

Needs Linux and Python 3.11 or newer. From the repository root:

```bash
cd projects/agent-sandbox-lifecycle
python3 -m venv .venv && source .venv/bin/activate
pip install ".[dev]"
python -m pytest -q
uvicorn sandbox_lifecycle.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` first for model wording.

## Technical details

- **Secrets:** the job does not receive the planted deploy token in its environment unless you remove that control.
- **Labels:** the page shows the tier a reply names, and says when the built-in template was used.
- **Previews:** a preview expires after ten minutes and a timer retires it soon after. The page shows it in a sandboxed frame.
- **Shared state:** runs and the audit log are held in memory and are not private between visitors.
- **Gaps in the hook:** it watches Python events. A check such as whether a file exists is not one it handles.
- **Dependencies:** nothing is installed. Pinned versions are looked up in a small list in the code.
- **Onboarding:** the limits are used, cut to whole numbers except wall time. The template does not change what runs. The list of allowed network hosts is checked but not applied.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. It sends the cause, up to three log lines and a visitor address.
- **Fallback:** with no server set, a refused connection or an `offline` reply, you see the template. Some broken replies are not handled, such as null content, and the run stays in `diagnosing`.
- **Not included:** containers, a real agent, a real package index, sign-in.
