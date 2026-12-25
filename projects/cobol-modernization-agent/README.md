# Rewrite old COBOL rules and test the result

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cobol-modernization-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)](https://langchain-ai.github.io/langgraph/)

Companies run billing and payroll on old COBOL that few people can still read. A rewrite that
is off by one cent is a real problem. This app drafts the rewrite in Python, runs old and new
side by side, and pauses for a person to approve.

**Live demo: [cobol-modernization-agent.demo.tanglement.ai](https://cobol-modernization-agent.demo.tanglement.ai)** (it did not answer when this page was written)

The three sample programs and their figures are invented.

![A run of the agent with the extracted rules and the verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cobol-modernization-agent/docs/main.webp)

## Try it

1. Pick a program and press **Run the agent**. You see its rules with line numbers, the agent's steps and each attempt with its verdict.
2. Press **Approve this rewrite**. The page says the slice may start in shadow mode.
3. Under **Review AI-written code**, press **Check this code**. The loaded sample rounds where COBOL cuts off, and the table shows inputs where the results differ by a cent.
4. Pick another sample from the list and check it: an off-by-one, a dropped rule, a float used for money, or a call that is not run.

## What it does

| Part | What it does |
|---|---|
| Run the agent | Extracts rules, drafts a rewrite, tests it and waits for approval |
| Review AI-written code | Checks a sample or your edit with the gate |
| Incremental roadmap | The three programs in order of a sample risk score, with exit and rollback notes |
| Gate eval | Labelled drafts the gate should pass or reject |
| Same tools over MCP | Rules, a legacy run and the review for a coding assistant |

## How the AI is kept honest

- **Rules, verdict and roadmap order come from code.** A parser extracts the rules and code decides pass or reject. The limit: the model's plain-English explanation is shown without any check.
- **A rejected model draft can be retried once.** The fallback is a plain translator, whose code passes the same gate for the three samples. It reads only this small subset of COBOL.
- **Generated code is screened before it runs.** A draft with a loop or `import os` is refused. The limit: there is no separate process.
- **The run pauses for a person.** Approval only marks the run as released. There is no sign-in.

![A rejected rewrite with the inputs where the results differ](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cobol-modernization-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Parse rules] --> D[Model draft] --> G[Gate]
  G -->|rejected once| D
  G -->|rejected again or no draft| T[Translator] --> G2[Gate] --> H[Person approves]
  G -->|passed| H
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Workflow | LangGraph, with runs held in memory |
| AI | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8091
```

## Technical details

- **The model is optional.** Without a gateway the translator writes the code. The app sends no key and no model name; the gateway picks. Some malformed replies make the run fail.
- **COBOL subset:** `PIC`, `COMPUTE`, `MOVE`, `ADD`, `SUBTRACT` with `GIVING` and nested `IF`. Extra decimals are cut unless `ROUNDED`. No files, copybooks, tables or PERFORM.
- **Cases:** at most 240 per program. This is boundary testing, not proof.
- **MCP:** `POST /mcp` with `initialize`, `ping`, `tools/list` and `tools/call`.
- **Privacy:** when the model is used, the program and the caller's address go to the gateway. A retry also sends the rejected draft and why it failed.
- **Data:** runs are held in memory, so a restart drops them.
