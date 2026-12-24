# Brief Workflow Preflight

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://brief-workflow-preflight-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An advertising agency builds AI workflows that turn a client brief into first ideas. One test
run looks fine, and then a rush job sends an unreleased product name to a free tool. This app
reads the workflow file, finds every route client material can take, and repairs the risky ones.

**Live demo: [brief-workflow-preflight-demo.tanglement.dev](https://brief-workflow-preflight-demo.tanglement.dev)**

All clients, products, tools and results are invented.

![A workflow with five problems, and the test run that missed three of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brief-workflow-preflight/docs/screenshot.png)

## Try it

1. Read the red banner. The sample workflow has five problems, and its normal test run finished without an error and never reached three of them.
2. On the first problem, press **Show it in a test run**. The app switches **Turnaround** to Rush, and the free tool is given the client, the product name and the budget, marked in red.
3. Press **Hide these values from the tool**. The same test runs again. The tool now sees `[Product name]`, and the email to the client still has the real name.
4. Press **Fix all 4**. New steps appear on the map with a dashed border, and the banner turns green.
5. Set **Account lead** to "says no" and press **Run the test**. Nothing leaves the agency.

## What it does

| Part | What it does |
|---|---|
| Workflow map | Draws the n8n export, the route of the selected problem and the steps that ran |
| What has to change first | Each problem with its reason, its route, a test that shows it and a repair |
| Who is given what | Every tool, the level it may see and the brief fields that can reach it |
| Test run | Runs the steps on one brief, with a refused approval, an expired key or a timeout |
| The agency's rules | Editable terms for each tool, a level for each field, the embargo date and the library |
| Check your own workflow | Takes a pasted or opened n8n export |
| Downloads | The repaired workflow, and a run sheet for the team library |

## How the AI is kept honest

- **Rules give the verdict.** The model only writes the sample drafts.
- **A draft inherits its prompt.** Text written from a confidential brief still counts as confidential, and one client's records stay marked until a filter on that client removes the rest.
- **An approval has to be real.** It counts only if the person was shown that draft and the next step reads the yes.
- **Repairs are checked.** A repair is offered only if a fresh check no longer finds the problem and finds no new blocking one.
- **Drafts are checked too.** A reply with a figure that is not in the prompt, or a changed placeholder, is replaced by a plain draft made by rules. The screen says which one you are reading.

![The free tool is given an embargoed product name on a rush brief](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brief-workflow-preflight/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  J[n8n export] --> P[parse.ts]
  P --> T[trace.ts: which field can reach which step]
  R[Tool terms, field levels, embargo date] --> C[rules.ts: problems]
  T --> C
  C --> F[fixes.ts: repair, then check again]
  F --> J2[Repaired n8n export and run sheet]
  P --> D[dryrun.ts in a web worker]
  D -->|prompt text| S[FastAPI]
  S -->|optional| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 18, Vite |
| Reading expressions | acorn, a JavaScript parser |
| Server | Python 3.11, FastAPI, httpx |
| Model | Any OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | Vitest and pytest |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
PYTHONPATH=src uvicorn preflight.main:app --port 8080
```

## Technical details

- **Privacy:** the workflow stays in your browser tab. Only the prompt text of a test run goes to the server, which passes it to the model and stores nothing.
- **Code in pasted workflows:** it runs in a web worker whose security policy blocks network access. A run that never ends is stopped after four seconds.
- **Unknown things are treated strictly.** A tool that is not listed may see public fields only. An unlisted field counts as confidential. An expression that cannot be read counts as carrying everything its step was given.
- **Tool levels:** no agreement or training on inputs means public only. Keeping inputs for more than 30 days means internal, up to 30 days means confidential, and not keeping them means embargoed. This is an example policy.
- **Tests:** the five repairs are applied in all 120 orders, and each result is run on a standard and a rush brief.
- **Limits:** up to 200 steps. Tools are matched by service or web address, not by login, so two accounts of one service share a row. Python code steps and sub-workflows are not run. Real tools are never called, so logins are not tested.
- **Not included:** a connection to a live n8n server, sign-in and saved history. The repaired file has not been tried in a running n8n.
