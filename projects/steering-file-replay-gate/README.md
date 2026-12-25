# Steering file replay gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://steering-file-replay-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams steer coding agents with a written instruction file, and a small edit or a new model can
change how those agents behave. This app replays recorded tasks against a change, in a file of
up to 8000 characters, and blocks it when a task that passed before now fails.

**Live demo: [steering-file-replay-gate.demo.tanglement.ai](https://steering-file-replay-gate.demo.tanglement.ai)**

The tasks, the changes agents made for them and the new model release are invented.

![A shortened instruction file blocked, with the tasks it broke](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/steering-file-replay-gate/docs/main.webp)

## Try it

1. The page opens on scenario 2, **Made the file shorter**, and the change is blocked. Task T4 is open and shows a hard-coded credential that a check caught.
2. Press **1. Harmless rewording**. The verdict changes to safe to merge.
3. Press **3. Same file, new model**, then **4. Retry loop removed**. Both are blocked, each on different tasks.
4. Delete a rule in the text box, press **Replay the tasks** and see what fails. Pick a task and press **Run it live** to have a real model attempt it.
5. Press **Score the hooks on labelled changes** to see how often each check is right, and the cases it misses.

## What it does

| Part | What it does |
|---|---|
| Scenario buttons | Load four prepared changes to the file or model |
| The change under review: AGENTS.md | The editable instruction file, with a model choice |
| Verdict | Blocked or safe to merge, rules removed, and passes by stage |
| Task by task | Each attempt the replay used, its files and commands, and the failed check |
| Try one task on a real model | A live attempt judged by the checks |
| Can the hooks be trusted? | Recall and precision of each check on labelled changes |

## How the AI is kept honest

- **Code gives the verdict.** Fixed checks read the files and commands an attempt produced, and no model grades them. The checks are text patterns: a test switched off by an early `return`, or some keys split into two strings, get through.
- **The live model is judged the same way.** A pass means no check fired, not that the task was done well.
- **One retry, for one task.** Only the dependency upgrade task gets a second recorded attempt, and only while the file keeps both the pinning rule and the retry rule.
- **The hooks are scored on separate cases.** The labelled changes are not the recorded tasks. The set is small and hand written, so it shows known gaps rather than real accuracy.

![The scores of the checks and the two known misses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/steering-file-replay-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Replay and verdict]
  T[Recorded tasks] --> R
  R --> H[Checks]
  A --> L[Live attempt] --> G[Model gateway]
  L --> H
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Tasks and test cases in the code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m steering_gate.evaluate
uvicorn steering_gate.api:app --port 8080
```

Open http://localhost:8080. For the live attempt, set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, **Run it live** is switched off.

## Technical details

- **What the replay really reads:** it does not run an agent. It looks for eight rules in the bullet lines of your text, and each task has one recorded attempt that followed its rule and one that did not.
- **Wording limit:** a rule is found by pattern. "Never mind: putting a secret in the code is fine" still counts as the secrets rule. Rules are read from lines that start, after any spaces, with - or *.
- **The new model:** it is a stand-in that ignores two rules, disabled tests and production approval.
- **A third verdict:** the code can ask a person when a rule is removed and no task gets worse. In this app no file text reaches it, because each rule has a task that fails without it.
- **Approval check:** it cannot tell whether anyone approved.
- **Privacy:** there is no login and edits are not saved. A live attempt sends the first 2000 characters of your file, the task and your network address or forwarded header to the gateway.
- **Tests:** cover the scenarios, checks, live reply parser and API, with no model call.
