# A Merge Gate for Code Written by AI Agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://health-agent-merge-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Coding agents can open changes faster than people can check them. This demo is a gate for
a health app's code: it blocks some dangerous changes, such as one member reading
another's records, and can take the agents' access away.

**Live demo: [health-agent-merge-gate.demo.tanglement.ai](https://health-agent-merge-gate.demo.tanglement.ai)**

The changes, credentials and track record are invented.

![An agent's change blocked, with the line and the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-agent-merge-gate/docs/main.webp)

## Try it

1. Press **One member can read another's diary**. The change is blocked, with the line and a fix.
2. Press **The agent switches off the scanner**, then **Health data sent to an outside model**. Both are blocked.
3. Press **A safe change merges**. The page says it merges itself; nothing is really merged.
4. Press **Risk spikes: claw back**, then **Simulate a risk spike: claw back**. The agents drop to "Suggest only", two queued changes are pulled and three credentials are marked revoked. Press **A safe change merges** again: it is now held.
5. Press **Try your own change**, then **Run the gate**. On the result, **Ask a second model to review it** shows up to two concerns it can tie to added lines.

## What it does

| Part of the page | What it does |
|---|---|
| Agent pull requests | Ten prepared changes, each with its verdict |
| Try your own change | Runs the rules on a pasted diff |
| Risk spikes: claw back | Phases, criteria, credentials and the clawback |
| Evaluation | The rules scored on the ten labelled changes |

## How the AI is kept honest

- **Code gives the verdict.** Patterns over the added and removed lines look for six kinds of flaw. A finding blocks; a clean change whose path starts with a sensitive folder goes to a code owner. Limit: a flaw the patterns do not describe is not found.
- **A model can only tighten.** Its concern moves "May merge" to "Code owner" in the review result and changes nothing else. Limit: it does not move the badge above or block anything.
- **Each clawback step is checked.** After each step the code tests that it took effect. Limit: the tests read the demo's own memory, not a real repository or cloud account.

![The clawback with a check after each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-agent-merge-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Gate rules]
  A --> P[Phases and clawback, in memory]
  A -->|on request| R[Model review]
  R --> M[Model gateway, optional]
  R --> V[Quote check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Data | Changes written in `cases.py` |
| AI | An optional chat completions endpoint as a second reader |
| Tests | pytest and an evaluation script |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/health-agent-merge-gate
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m agent_gate.evaluate
uvicorn agent_gate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` for the second reader.

## Technical details

- **The rules** are narrow text patterns for: a removed access check, a secret, health identifiers sent out, a wildcard in a `.tf` file and a removed line in the gate's own files. Each catches only some spellings.
- **Sensitive paths:** `api/auth/`, `infra/iam/`, `.github/`, `api/integrations/` and `db/migrations/`.
- **Phases:** the page starts at phase 2 with a clawback drill 90 days old, so one criterion is not met. A clawback sets the phase to 0. **Reset** restores the start.
- **Evaluation:** the ten changes were written next to the rules, so it catches regressions and does not measure coverage.
- **Privacy:** a review sends the change's title, description, file paths, added lines and your address to the gateway. Do not paste real secrets or health data.
- **Model failures:** Some broken replies make the request fail.
- **Not included:** a connection to a repository, a real credential system, sign-in.
