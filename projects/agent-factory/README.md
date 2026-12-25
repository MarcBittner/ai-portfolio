# Build a tool-using agent from a settings record

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-factory.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams building assistants often rewrite the same parts each time: which tools it may use, how
it plans, and what it must not say. This app describes an agent as one settings record, runs it
with a visible trace, and generates a starter project from it.

**Live demo: [agent-factory.demo.tanglement.ai](https://agent-factory.demo.tanglement.ai)**

The built-in documents and sample questions are invented.

![The template list and a run with its answer and trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-factory/docs/main.webp)

## Try it

1. Open the page and press **Count days between dates**. The trace shows the date tool, its two dates and the answer 59.
2. Press **Try a prompt injection**. If your browser reaches no local Ollama, the answer gets a guardrail badge and no tool runs.
3. Press the gear button and tick **Human-in-the-loop** to see the setting. It is part of the settings record, but runs on this page do not pause for it.
4. In the same panel, choose Python or TypeScript and press **Download .zip** to get a generated project.

## What it does

| Part | What it does |
|---|---|
| Templates | Ready-made settings for general helpers and pipeline roles |
| Run | Plans, calls tools and shows the steps and an estimated token count |
| Spec panel | Edits the system prompt, tools, planner, routing mode, step budget and guardrails |
| Generate project | Writes a Python or TypeScript starter with a Dockerfile |
| Describe an agent | Proposes settings from a short description |

## How the AI is kept honest

- **Submitted settings are validated.** A record with an unknown tool name, or a step budget outside 1 to 12, is rejected.
- **Tools come from the allowlist.** The server's planners do not run a tool outside the chosen set. The separate `/tool` address takes its list from the request and allows each tool when none is sent.
- **The input check is a short list of patterns.** On server runs with the input guardrail on, listed jailbreak phrasing and requests to reveal the instructions are blocked. An "ignore previous instructions" line alone is flagged but runs, and other wording passes.
- **Output redaction matches fixed formats.** On server runs with the output guardrail on, a few key, token, email and number formats are replaced in the answer. Differently written values pass, and tool results in the trace are not redacted.
- **A local model path skips both checks.** In auto or local mode, with a reachable Ollama and a planner other than rule, the page can run the loop itself, and that path has neither check.

![The blocked prompt injection with its guardrail badge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-factory/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Input check]
  G --> P[Planner: native, model or rules]
  P --> T[Tools]
  T --> O[Output redaction]
  P -->|optional| M[Model provider]
  B -->|local Ollama| T
  A --> S[Project generator]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, pydantic |
| Page | One static HTML file |
| AI | Optional: Ollama, OpenRouter, Anthropic, OpenAI or a gateway; rules without one |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-factory
bash run.sh setup
bash run.sh test
bash run.sh demo
bash run.sh serve
```

Then open http://127.0.0.1:8017 in a browser.

## Technical details

- **Tools:** calculator, unit conversion, date difference, text statistics, pattern extraction, JSON lookup, knowledge base search and document fetch.
- **Durable runs:** approval pause, checkpoints and an audit log are written in `orchestrate.py`. The tests use it and generated projects get their own version. The web app's `/run` does not.
- **Local model:** in auto or local mode the page can drive an Ollama running on your own computer. Tools still run on the server, and a run completed this way gets no input check or redaction.
- **Token count:** an estimate from text length.
- **Not included:** sign-in, a database and real customer data.
