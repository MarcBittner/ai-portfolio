# Brief Workflow Preflight

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://brief-workflow-preflight-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For the person who builds AI workflows at an advertising agency. A test run looks fine,
then a rush job sends an unreleased product name to a free tool. This app reads the n8n workflow,
follows client material along its routes, shows the leak and offers a repair.

**Live demo: [brief-workflow-preflight-demo.tanglement.dev](https://brief-workflow-preflight-demo.tanglement.dev)**

All clients, products, tools and results are invented.

![A workflow with five problems, and the test run that missed three of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brief-workflow-preflight/docs/screenshot.png)

## Try it

1. The sample workflow has five problems. Its normal test run finished without an error and never reached three of them.
2. On the first problem, press **Show it in a test run**. **Turnaround** switches to Rush, and the free tool is given the client, the product name and the budget, marked in red.
3. Press **Hide these values from the tool**. Under **Quick drafter**, the tool now sees `[Product name]`. The email to the client still has the real name.
4. Press **Fix all**, which now counts 4. New steps appear on the map with a dashed border, and the banner turns green.
5. Set **Account lead** to "says no" and press **Run the test**. It ends with "Nothing would go outside the agency."

## What it does

| Part | What it does |
|---|---|
| Workflow map | The n8n export, the route of the open problem and the steps that ran |
| What has to change first | Each problem with its reason, route, test and repair |
| Who is given what | The level each tool may see and the brief fields that can reach it |
| Test run | Runs the steps on one brief, with a refused approval, an expired key or a timeout |
| The agency's rules | Editable tool terms, field levels, embargo date and library |
| Check your own workflow | Takes a pasted or opened n8n export |
| Downloads | The repaired workflow, and a run sheet |

## How the AI is kept honest

- **Rules give the verdict.** The model only writes the drafts of a test run. The rules are only as good as the terms and levels you enter.
- **A draft inherits its prompt.** Text written from a confidential brief still counts as confidential. Mixed client records stay marked until an exact filter on the client. Other filters are not recognised.
- **An approval has to be real.** It counts only if the person was shown that draft and a later step reads the yes. Whether they read it with care is not checked.
- **Repairs are checked.** A repair is offered only if a fresh check no longer finds the problem and finds no new blocking one. Hiding covers the exact text of a field, so another spelling still gets through.
- **Drafts are checked too.** A reply with a new figure or a changed placeholder is replaced by a plain draft made by rules. One-digit figures and other invented facts are not caught.

![After the repairs: the free tool is given placeholders, and a no from the account lead stops the email](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brief-workflow-preflight/docs/detail.png)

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
| Reading expressions | acorn |
| Server | Python 3.11, FastAPI, httpx |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL` that needs no key, optional |
| Tests | Vitest and pytest |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn preflight.main:app --port 8080
```

Open `http://localhost:8080`. For model drafts, set `LLM_GATEWAY_URL` and `LLM_MODEL` first.

## Technical details

- **Privacy:** the workflow stays in your browser tab. Only the prompt text of a test run goes to the server, and on to the model if one is set. The app stores nothing.
- **Code in pasted workflows:** it runs in a web worker whose security policy blocks outside addresses. Code that does not end is stopped after four seconds.
- **Unknown things:** an unlisted tool may see public fields only. An unlisted field counts as confidential.
- **Tool levels, an example policy:** no agreement or training on inputs means public only. Keeping inputs for more than 30 days means internal, up to 30 days means confidential, and not keeping them means embargoed.
- **Tests:** the five repairs are applied in all 120 orders, each checked on a standard and a rush brief.
- **Limits:** up to 200 steps. **Fix all** is offered for up to 12 problems. With several triggers, a test run starts from the first. Two accounts of one service share a row. Python steps and sub-workflows are not run. Logins and the repaired file are not tested in a running n8n.
- **Not included:** a live n8n connection, sign-in and saved history.
