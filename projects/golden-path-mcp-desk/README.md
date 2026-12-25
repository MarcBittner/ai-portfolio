# Golden path MCP desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://golden-path-mcp-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team's recommended way to build a service only helps if engineers and their coding
agents use it. This app offers that way as tools: ask for a new service in plain English and get
its starter files, check a change, and compare delivery figures.

**Live demo: [golden-path-mcp-desk.demo.tanglement.ai](https://golden-path-mcp-desk.demo.tanglement.ai)**

All teams and figures are invented, and nothing is created in any cloud account.

![A request turned into starter files for a new service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/golden-path-mcp-desk/docs/main.webp)

## Try it

1. On **1. Ask the platform**, press **New export service**, then **Run**. The page shows the chosen tool, who chose it, and eight files for a Go service with its Terraform and pipeline.
2. Press **Public payment webhook** and **Run**. When the built-in rules plan it, the service is public, has a queue and gets a tighter availability target. **A request to refuse** runs no tool.
3. Open **2. Review a change**, press **Risky agent-written change**, then **Run review gate**. The verdict is block, with four findings and their line numbers.
4. Open **3. Scorecard**. Teams on and off the golden path are compared, and platform work is ranked by payback. Press **Write the recommendation**.
5. Open **4. Connect an agent** and press **Call tools/list now** to see the three tools an agent gets.

## Screens

| Screen | What it does |
|---|---|
| Ask the platform | Turns a request into at most one tool call and shows the result |
| Review a change | Reads a unified diff and answers block, warn, pass or unreadable |
| Scorecard | Delivery figures over 8 weeks of generated history, and ranked investments |
| Connect an agent | The command that adds this server to Claude Code |
| Eval | Scores of the built-in planner and review rules, with the cases they miss |

## How the AI is kept honest

The model is optional. With `LLM_GATEWAY_URL` set, it proposes tool calls and words advice.

- **The review verdict does not come from a model.** Pattern rules read the diff line by line, and a model only words the advice under the result. The limit: a split credential can pass, and an open network rule is only looked for in Terraform files.
- **A model's tool call is compared with the built-in reading.** It is dropped if it picks another tool. For a new service it is also dropped for invalid arguments, or for public access the rules did not read in the request. It can still change the name, team, storage or tier, or make a public service internal.
- **Digits in a model's advice are checked.** Advice and the recommendation fall back to a template when a group of digits is not found in the facts. The limit: signs, commas, fractions and numbers written as words can slip through, as can wrong statements.
- **It runs without a model.** A keyword planner picks the tool and the page says so. The limit: it misses phrasings such as "is the platform actually making us faster?".

![A blocked change with four findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/golden-path-mcp-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Coding agent] -->|MCP over HTTP| A
  A --> P[Planner and checks]
  P -.->|optional| G[Model gateway]
  A --> S[Service template]
  A --> R[Review rules]
  A --> M[Scorecard]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Agent protocol | MCP over HTTP, written in the project |
| Page | One static HTML file |
| Model | Optional gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/golden-path-mcp-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m goldpath.evaluate
uvicorn goldpath.api:app --port 8080   # http://127.0.0.1:8080
```

## Technical details

- **Tools:** `scaffold_service`, `review_change` and `delivery_scorecard`, at `/mcp`. A client that calls them there skips the planner and its checks.
- **Generated files:** a Go service and test, a Dockerfile, ECS Fargate Terraform with a CloudWatch alarm, a pipeline, instructions for coding agents and the connection file. Service and team names are checked against a lower-case pattern, which lets a trailing line break through.
- **Generated pipeline:** on a pull request it posts the diff to `/api/review` and fails when the answer says block. Without the `PLATFORM_URL` repository variable the step passes.
- **Privacy:** there is no login and no database. With a gateway set, it receives your request text, review findings with file names and line numbers, or the top investment's figures, along with your network address.
- **Scorecard:** the history is generated from a fixed seed and the experience scores are written into the code. It shows a method, not a result.
- **Diffs:** keep the `diff --git` lines, or a second file can be misread.
- **Limits:** a diff is capped at 40,000 characters and an `/mcp` message at 100,000 bytes. `/mcp` and the API take no authentication, which suits a demo only.
