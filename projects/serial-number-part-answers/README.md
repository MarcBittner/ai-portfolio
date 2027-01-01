# Which spare part fits this machine, and is that right?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://serial-number-part-answers.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-server-000000)](https://modelcontextprotocol.io/)
![Claude Sonnet 5.6](https://img.shields.io/badge/Claude-Sonnet_5.6-D97757)

A spare parts desk must pick the right part for one machine, and old numbers get replaced. This app shows the
number, why it fits, each lookup, and whether code agrees.

**Live demo: [serial-number-part-answers.demo.tanglement.ai](https://serial-number-part-answers.demo.tanglement.ai)**

Every machine, part, price and stock figure is made up.

![A question about an old sensor number, the ordered part and the lookups in order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/serial-number-part-answers/docs/screenshot.png)

## Try it

1. Open the page. The question **WR4-0118: proximity sensor, old number on it** is answered: order WR-80103, **Right: passes 4 of 4 checks**, with the lookups in order.
2. Untick **With the desk's written rules (a Claude Skill)**. The order becomes WR-14741, a replaced number, and two checks fail.
3. Open **Evaluation: all 20 questions, checked by code**. It reads 20 of 20 right with the Skill and 9 of 20 without. Any result opens that run.
4. Under **Question from the parts desk** pick **My own: pick machine and serial number**. Choose FL-75, FL7-0363 and air filter, then press **Show the part**. The tools run now, the stock call fails, and stock reads unknown.

## What it does

| Part | What it does |
|---|---|
| Question from the parts desk | 20 questions, or your own machine, serial and part from lists |
| Answer | Part number, why it fits, four checks, the model's words |
| Lookups, in order | What each call sent and got back |
| Parts system | REST API over 145 parts, machine register, stock and price |
| MCP server at `/mcp` | `check_serial`, `search_parts`, `get_part`, `get_stock` |
| The Skill | `SKILL.md` and a script that picks the current number |
| Cache and cost | Tokens of the run, priced with and without the cache |

## How the AI is kept honest

- **Code judges every answer.** Part number, serial range, no replaced number offered, stock only from a tool. The limit: part numbers are read from the closing lines, so one offered only in the text passes.
- **Runs are recorded, not typed.** `eval/record.py` saved what `claude -p` returned for each question, with and without the Skill. It only cuts a local folder name from one command.
- **The gap is shown for what it is.** Both sides get the same tools and prompt, which asks for an ALTERNATIVE line. Of 11 wrong answers without the Skill, seven only offer a replaced number, a rule only the Skill tells the model. Four order the wrong part.
- **Failures are said, not guessed.** An unregistered serial number gets no part. A stock lookup that fails leaves stock unknown.
- **Cache figures are measured.** Over the 20 runs with the Skill, 1,020,674 tokens were read from the cache and 99,160 written. Input cost $0.50, against $2.24 at the base price. Without the Skill it was $0.22 against $0.71, so the Skill costs more. Counts include Claude Code's own prompt.

![The same question without the Skill, marked wrong](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/serial-number-part-answers/docs/detail.png)

## Who runs it this way

Opened December 31, 2026.

- [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview): a `SKILL.md` with a name and description, plus scripts, loaded when needed.
- [MCP tools](https://modelcontextprotocol.io/docs/concepts/tools): tools have a schema, failures are marked `isError`, and apps should show when a tool is called.
- [Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching): the token count fields and prices. Sonnet 5.6 cache reads cost 0.05 of the base input price, where most models cost 0.1.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> R[(Recorded runs)]
  A --> K[checks.py]
  A -->|own serial number| M[MCP server /mcp]
  A --> S[Skill script]
  C[claude -p, while building] --> M
  C --> S
  C --> R
  M --> P[Parts REST API]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Tools | Official MCP Python SDK, streamable HTTP |
| Model | Claude Sonnet 5.6 through Claude Code, recorded |
| Data | Built in memory from a fixed seed |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/serial-number-part-answers
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m partdesk
```

Open http://localhost:8080. To record again, with the app up and Claude Code signed in: `python eval/record.py <empty folder>`.

## Technical details

- **Privacy:** no sign-in or cookies. The server log can hold looked-up part and serial numbers.
- **Limits:** tool arguments and tool server requests are size capped. No rate limit.
- **Data:** nothing changes on the server, so **Reset sample data** restores your view.
- **Tests:** the rule, the checks, the script for every machine, each failure.
- **Assumptions:** a replaced part covers the same serial range as its successor, and replaced stock is never sold.
- **Left out:** chat and live model calls, so every model answer can be inspected.
- **Main choice:** a Skill script picks the number. Not taken: the model comparing serial ranges.
- **At ten times the size:** a database, paged search and sampled questions.
- **People's data:** none held, so no duties arise from it. A real desk's customer records would bring some.
