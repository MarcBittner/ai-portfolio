# A machine shows a fault code. Which part goes on the truck?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fault-code-part-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.3-1C3C3C)](https://pypi.org/project/langgraph/)
[![MCP](https://img.shields.io/badge/MCP-Python_SDK-000000)](https://pypi.org/project/mcp/)
![Claude Haiku 5.5 and Opus 5.6, recorded](https://img.shields.io/badge/Claude-Haiku_5.5_and_Opus_5.6_recorded-D97757)

A technician at an equipment dealer is about to drive out to a machine that stands still. The app reads its
fault code, asks the dealer's systems, and names the part to take, or says to take none yet.

**Live demo: [fault-code-part-check-demo.tanglement.dev](https://fault-code-part-check-demo.tanglement.dev)**

The dealer, machines, fault codes, part numbers, pages and stock are made up. Do not use this on a real machine.

![One fault, the part to take and the facts behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fault-code-part-check/docs/screenshot.png)

## Try it

1. Leave the first fault chosen, compact loader LD4-0547 with code 412/3, and press **Find the part**. You read: take cable set K-4471 and leave the sensor.
2. Under **Why this part fits this machine** press **Open: Service manual LD4B: charge air pressure**. The sentence is marked. Close it.
3. Choose generator set GN2-0093, set **Who reads the manual pages** to **the large model** and press **Find the part**: charge air hose H-3171.
4. Set the menu to **the small model** and press again. It now names no part, every check lets that pass, and the line below says **Not ready for release**. **How it is decided** holds all 60 test faults.

## What it does

| Part | What it does |
|---|---|
| Fault and reader menus | Eight prepared faults and 52 more; the small model, the large one, or both in turn |
| The one sentence | Written by code from the checked answer. The only model text shown is the quoted page sentence |
| Facts with sources | What the code means, why the part fits this serial number, where it lies, what was done before |
| Test line | The 60 faults for this choice of reader, and whether it may be released |
| What was asked | Each system call with its result and time |
| How it is decided | The path, search and reading counted apart, six checks, the table of 60 |

## How the AI is kept honest

- **Code picks the pages before any ranking.** Machine type, serial range and controller filter first. BM25 word search ranks what is left. On the 60, no page of another serial range was handed over.
- **Six checks that do not know the answer.** The number is in the parts list, fits the serial, is current, its quoted sentence stands in a handed page, that page fits the code, and no open bulletin says otherwise.
- **A failed check goes up, then to a person.** In the third choice the same prompt goes once to the large model. On these recordings no check failed, so this path shows only in the tests.
- **What the checks cannot see is counted.** The small model got 58 of 60 right. Both misses named no part and passed all six. The large model got 60. Neither named a wrong part.
- **Silence is "unknown".** With the manual or bulletin system silent, no part is named. With a stock system silent, the part stands and its place is unknown.

No wrong part in 60 still allows about 1 wrong in 20 (the rule of three: 3 divided by 60).

![The checks, the two retrieval counts and the table of test faults](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fault-code-part-check/docs/detail.png)

The replies are recorded. The `claude` command line tool sent the saved prompts to Claude Haiku 5.5 and Claude Opus 5.6, at most ten to one fresh reader, with no tools. A reply is used only when the hash of the prompt built now fits it. Cost is estimated at four characters a token.

## Why LangGraph here

The path is fixed and known in advance, so it is a graph, not a free agent. LangGraph gives side-by-side calls (`Send`), a time limit and one retry for each system, and a conditional edge for answer, large model or person. Code decides which systems are asked, because the serial number, controller and part numbers already say it.

Microsoft Agent Framework would speak for a firm that runs on Azure and .NET. It was not run here.

## Who runs it this way

- [Optimizing for cost and intelligence](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence): compare cost per completed task, and re-run only failures at a higher setting.
- [Choosing a model](https://platform.claude.com/docs/en/about-claude/models/choosing-a-model): benchmark tests for your own use case.
- [Pricing](https://platform.claude.com/docs/en/about-claude/pricing): the prices used for the cost line.

These could not be opened while this was built, so nothing is quoted from them: the [LangGraph fault tolerance page](https://docs.langchain.com/oss/python/langgraph/fault-tolerance), the [MCP tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) and Microsoft's [Agent Framework overview](https://learn.microsoft.com/en-us/agent-framework/overview/agent-framework-overview). The fault code standard for heavy vehicles (SAE J1939-73), public fault code tables and dealer parts systems were not checked. The five failure type meanings here are not verified against them.

## Architecture

The twelve systems are twelve MCP servers, each with its own tool and input and output schemas. To stay small they run inside the one process, and each call goes through a real MCP client session.

```mermaid
flowchart TD
  A[Read the code] --> B[Machine register, fault code book]
  B -->|unknown or silent| Z[Take no part]
  B --> C[Manual, bulletins, history, warranty]
  C --> D[Choose pages: filter, then BM25]
  D -->|no manual or bulletins| Z
  D --> E[Parts list, replaced numbers]
  E --> F[Read: a recorded model reply]
  F --> G[Check: six rules]
  G -->|failed, once| F
  G -->|failed again| H[A person]
  G --> I[Branch and truck stock, then other branches and supplier]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Orchestration | LangGraph `StateGraph` |
| Systems | Official MCP Python SDK |
| Search | BM25 in plain Python, no vector database |
| Page | Plain HTML, CSS and JavaScript |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11. No key and no network while it runs.

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m faultpart   # http://localhost:8080
```

## Technical details

- **Privacy:** nothing a visitor chooses is stored. Tracing to outside services is off.
- **Limits:** the app takes only a fault number from 1 to 60 and one of three readers.
- **Tests:** the right answers sit in `evalkey/`, which the app never imports. A test reruns all 60 and compares the counts shown.
- **Size:** about 120 MB of memory in use and about 110 MB of Python packages on `python:3.11-slim`. The image was not built here.
- **Assumptions:** one dealer, made-up machine types, a history the dealer trusts.
- **Left out:** chat, photos, work orders and ordering, because the job is one answer before leaving.
- **Choice not taken:** one agent that picks its own tools. A fixed graph asks the same systems for the same fault every time.
- **At ten times the size:** the servers move to their own processes, and search needs an index.
- **Data and duties:** all data is invented and in the code. A real one would hold service history and customer machines; the law on that was not checked.
