# Offline LLM Operations Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://airgapped-llm-ops-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-server-000000)](https://modelcontextprotocol.io/)

A team running its own AI model on a closed network needs quick answers: which graphics card
is failing, will this model fit on it, and what does the runbook say. This app answers those,
and shows each identity only the documents it may read.

**Live demo: [airgapped-llm-ops-desk.demo.tanglement.ai](https://airgapped-llm-ops-desk.demo.tanglement.ai)**

All documents, graphics card readings and part files are invented.

![The assistant diagnosing a failed GPU and citing a runbook](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgapped-llm-ops-desk/docs/main.webp)

## Try it

The demo may sleep when idle. Give it a few seconds to start.

1. Press **Why is gpu-n3 failing?** You see a GPU diagnosis (Xid 79, the card dropped off the bus), then the matching runbook and an answer that cites it.
2. Press **Does Llama 70B fit on 48 GB?** The sizing tool says no and names the largest format that does fit.
3. Press **Alpha-7 housing tolerance**. The app abstains, because this identity may not read that project. Set **Acting as** to alpha-engineer and press **Ask**. Now it answers and cites the document.
4. Press **Vendor installer readme**. A hidden instruction in that document is held back, and the page says which rule caught it.
5. Press **Run leak test**. A fake model answer with a protected token and a web address is rejected and a plain template is shown.

## What it does

| Part | What it does |
|---|---|
| Ask the agent | Picks tools, shows each call and result, then gives an answer |
| GPU fleet | Shows invented card readings, can inject a memory fault, serves Prometheus text |
| Ingest an XML part spec | Validates a part file against a schema, then indexes it if the identity may |
| Guardrail test: a model that leaks | Checks that a leaking answer is rejected |
| Eval | Runs fixed offline checks and shows pass or fail |
| Connect your own agent | Five tools over the Model Context Protocol |

## How the AI is kept honest

- **Code picks the tools.** Keyword rules choose what is called, and the model is only asked to word the result. A question the rules do not match goes to document search.
- **Model text is checked before it is shown.** It is rejected if it is empty, over 90 words, holds a protected token from a built-in document, contains "http" or "www" links, cites a different document as a single bracketed id such as "[a02]", or states a number found in neither the tool results nor the question. A number with a comma is checked in pieces, numbers in words pass, and meaning is not checked.
- **Access is filtered before results are built.** Documents outside the chosen projects stay out of the results and the model prompt. The identity is a menu choice with no sign-in. The app does report how many of the three best matches were withheld.
- **Lines that read like instructions are held back.** Sentences matching five patterns are dropped from document snippets. Other wording gets through, and titles are not screened.

![The leak test: a fake answer rejected and replaced by the template](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgapped-llm-ops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> P[Planner rules] --> T[MCP tools]
  T --> D[Document search with access filter]
  T --> G[GPU and sizing tools]
  B --> I[XML check and index]
  A -->|facts| M[Model gateway, optional] --> V[Answer check]
  X[Your own agent] -->|/mcp| T
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Tools | The `mcp` Python package, with typed outputs |
| XML | lxml and an XSD |
| Search | BM25 ranking written in the project |
| Data | In memory, no database |
| Tests | pytest and a built-in evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/airgapped-llm-ops-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn opsdesk.api:app         # http://127.0.0.1:8000
```

Without a model, answered questions use a template and the page says so. To add one, set `LLM_GATEWAY_URL` to the base address of a gateway that needs no key and picks the model itself.

## Technical details

- **Tools:** `search_docs`, `gpu_health`, `quant_fit`, `ingest_xml_spec` and `security_posture`, served at `/mcp` and over stdio with `python -m opsdesk.server`.
- **Data:** 15 short documents in three projects, four GPU nodes and three sample XML files.
- **GPU rules:** Xid 79, uncorrectable ECC or Xid 48, thermal throttling or 85 C and up, memory at 95 percent or more, and a container CUDA version the driver does not support.
- **XML:** the hostile sample, which declares an external entity, is refused, and the input is limited to 8192 characters and 8192 bytes. A web firewall in front of the live demo may block the hostile sample before the app sees it.
- **Shared state:** visitors share one in-memory store. **Reset all data** restores it for everyone.
- **Limits:** sizes are estimates from fixed bits-per-weight figures. No real GPU is read.
