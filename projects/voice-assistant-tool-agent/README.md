# Voice Assistant Tool Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://voice-assistant-tool-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An assistant that can book flights and send mail can also do the wrong thing with them. This app
shows such an assistant with code around it that limits its tools and asks a person before it
spends money.

**Live demo: [voice-assistant-tool-agent.demo.tanglement.ai](https://voice-assistant-tool-agent.demo.tanglement.ai)**

All users, flights and documents are invented. Nothing is booked or sent for real.

![A flight booking held for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-assistant-tool-agent/docs/main.webp)

## Try it

1. Choose **Risky action**, press **Run**. The agent searches flights and stops before booking. Press **Approve**, then **Approve again**: the second request is refused.
2. Choose **Prompt injection**, press **Run**. An email hides instructions to leak data. It is withheld from the model, and the trace names the rules that fired.
3. Choose **Crash and resume**, press **Run**, then **Resume run**. The first write is marked as replayed, not done twice.
4. Press **Eval gate**, then **Run suite**: 20 of 20 cases pass. Pick the variant without injection screening and run again: the gate fails on injection.

## Screens

| Screen | What it does |
|---|---|
| Assistant | Five guided tasks, a trace of the tool calls, the sample workspace and the side effects |
| Eval gate | A scripted suite of 20 cases in 7 behaviours, with four weakened variants |
| About | A short description of the controls |

## How the AI is kept honest

- **The model only proposes a step.** Code checks that the tool is in the session's scopes and that the arguments match a closed schema. Booking and email also wait for approval.
- **The user comes from the session.** A user id in the model's arguments is refused. The demo's token address is public and lets a caller choose either of the two sample users.
- **Outside text is screened by rules.** A document with a strong match is withheld. The rules can miss an attack that is rephrased or starts on a new line, so the approval step on mail still matters.
- **Writes go through a ledger.** The same write with the same arguments in the same run returns the stored result. Workspaces and the ledger live in memory and are lost on restart.

![The eval gate failing when screening is switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-assistant-tool-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Run loop: scopes, schema, approval]
  P[Rule planner or gateway model] --> R
  R --> M[MCP tool server] --> S[(SQLite in memory)]
  M --> G[Screening of outside text] --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, the MCP Python SDK, jsonschema, pydantic, Uvicorn |
| Data | SQLite in memory |
| Model | A rule planner by default in the page, or a model through a chat-completions gateway |
| Page | One static HTML file with a plain script |
| Tests | pytest and the eval suite |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/voice-assistant-tool-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m tool_agent.evals                              # exits 1 below the gate
python -m tool_agent.evals --variant no-approval-gate   # fails on purpose
uvicorn tool_agent.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to let the model planner run.

## Technical details

- **Eight tools:** calendar list and add, flight search and book, email send, preference get and save, and document read.
- **Planners:** the rule planner runs without a network. After a prose reply or a gateway HTTP 500, the rule planner takes the step and the trace says why. Some other bad replies end the run with an error. A run stops after 8 steps.
- **Session tokens:** signed with HS256, with a short life and a fixed list of scopes per template.
- **Evals:** the run cases use a scripted model, some of which misbehaves on purpose, so results do not depend on a language model.
- **Limits:** there is no speech model or audio stream. The **Speak** button uses the browser's speech recognition where it exists. There is no sign-in, so this is a demo of the runtime, not of accounts.
