# An agent that uses text tools over MCP

[![Live demo: none](https://img.shields.io/badge/live_demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/mcp-forge)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams want an assistant that can hide personal details, spot trick instructions, read an invoice
and grade an answer. This app offers those four jobs as tools that other programs can call. It also
has a small agent that picks the tools for a task and shows each step it took.

**Live demo: [none listed, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/mcp-forge)**

Run it on your machine. The sample names, invoices and card numbers are invented.

![A task, the tools the agent called and its answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mcp-forge/docs/main.webp)

## Try it

1. Start the app (see Run it) and open it.
2. Press **Redact a support ticket, then check it for injection**. The trace shows two tool calls: three personal details are hidden, then the scan says block.
3. Press **Extract the invoice total and grade it**. Six invoice fields are found and the total scores as a match.
4. In the **Task** box type "Translate this: hello" and press **Run agent**. No tool is called, and the answer says what you can ask for.
5. Open **Connect your client**. It shows the address for your own MCP client and lists the four tools.

## Screens

| Screen | What it does |
|---|---|
| Demo | Three sample tasks, a task box and the trace of tool calls |
| Connect your client | Setup text for other MCP clients and the live tool list |
| About | A short account of the tools and the safety limits |
| Engine Diagnostics | Service status, the active model provider and the tool count |

The tools are redact_pii, scan_prompt, extract_fields and score_answer.

## How the AI is kept honest

- **Tool arguments are checked before the call.** The agent compares them with the tool's published schema and records an error when they do not fit. The limit: a well-formed argument can still be the wrong text.
- **A run has a tool budget.** The agent makes at most 6 tool calls in one run. The limit: the model can be asked seven times, and a slow model makes a long run.
- **Some secret shapes are masked.** The task is masked before the agent sends it to a model. The patterns cover a few key and token formats. The limit: other formats pass, and names, emails and phone numbers go to the model as typed.
- **It works without a model.** A keyword planner picks tools from the first line of the task, or the words before the first colon. The limit: it follows keywords.

![The tool list and client setup](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mcp-forge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> G[Agent loop]
  G --> R[Model route or keyword planner]
  G --> C[MCP client]
  C --> S[MCP server with four tools]
  X[Your MCP client] --> S
```

The agent reaches the server over stdio by default, or in memory or HTTP. Your own client can use the
`/mcp` address or start the server over stdio.

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Protocol | The `mcp` package, server and client |
| Checks | JSON Schema and Pydantic |
| Models | Optional: a local Ollama, Anthropic or OpenRouter |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run from the project folder.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn mcp_forge.api:app --port 8000     # http://localhost:8000
```

The **Connect your client** tab shows how to add the running server to another program.

For a model, set `ANTHROPIC_API_KEY` or `OPENROUTER_API_KEY`, or run Ollama. If you serve on another
port, set `PORT` to match, so the HTTP transport can find the server.

## Technical details

- **Routing:** in the default mode the order is Ollama, Anthropic, OpenRouter, then the keyword planner. Most network and parsing failures move the agent on to the next one.
- **Request size:** a task box entry is limited to 8000 characters.
- **Privacy:** with a model configured, your task and the tool results go to that provider.
- **Access:** the `/mcp` address has no sign-in. The four tools keep no state.
- **Tools:** redaction and scanning are pattern rules, so they miss what the patterns do not describe. Extraction is built for invoices.
- **Not included:** user accounts, rate limits and saved runs.
