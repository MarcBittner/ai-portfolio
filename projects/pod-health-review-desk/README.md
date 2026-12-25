# A weekly desk for the manager of one engineering team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pod-health-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A manager of a small engineering team has to find stuck work, report it upward and write
fair reviews. This app finds the risks, drafts the report and checks the wording with code
before the manager sees it.

**Live demo: [pod-health-review-desk.demo.tanglement.ai](https://pod-health-review-desk.demo.tanglement.ai)**

The team, its work items and its evidence are invented.

![Delivery risks found and the drafted weekly update](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pod-health-review-desk/docs/main.webp)

## Try it

1. Press **Scan without second pass**, then **Scan with second pass**. Nine candidates come down to five real problems.
2. Press **Draft the update**. You get a summary and a table with a recommended step and an alternative for each risk.
3. Press **Try sending as a pod member**, which is refused, then **Approve and send as manager**. Sending is also refused if the draft failed the number or item check.
4. Press **Check an unfair draft**. Two sentences are rejected and the one with a citation passes.
5. Press **Explain** beside prompt v4, which is held because its runs disagree. Then press **Show the audit chain**.

## What it does

| Part of the page | What it does |
|---|---|
| Find what is stalled, blocked or unowned | Raises candidates by thresholds, then drops some that the records explain |
| Draft the weekly escalation | A summary, options per risk and a send button for the manager |
| Write a fair review | Drafts from evidence, or checks a paragraph you paste |
| Ship the model change? | Ship, hold or keep the current version, from bundled test results |
| Eval and audit | An offline scorecard and the chained log of your session |

## How the AI is kept honest

- **The risks come from code.** Thresholds raise them, and a second pass checks leave, planned unblock dates and recorded deferrals. The limit: it knows only those three reasons.
- **The summary is checked for ids and numbers.** It falls back to a template if it cites a work-item id that is not a verified risk, or says "guarantee", "definitely", "always" or "never". The limit: the number check can be passed, and meaning is not checked.
- **Review paragraphs are checked for citations.** The text is split after ".", "!" or "?" followed by a space. A part with no tag such as [E5], or with another engineer's tag, is rejected. The limit: a grouped tag beside a valid one, or a merged sentence, can slip through, and support is not checked.
- **The release decision is computed.** The model only explains it, and decimals it states with a leading digit are compared with the computed ones. The limit: other wording is not checked.
- **Sending needs the manager role.** Another approver is refused. The limit: the role is a field the caller sends, and there is no sign-in.

![The review check rejecting an unfair paragraph](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pod-health-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Scan and second pass]
  A --> R[Review check]
  A --> G[Release gate]
  S --> M[Chat completions endpoint]
  R --> M
  G --> M
  M --> C[Code checks or template] --> B
  A --> L[Audit chain per session]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Data | No database. The team is bundled, sessions are in memory |
| AI | Optional. A chat completions endpoint that needs no key or model name, set in `LLM_GATEWAY_URL` |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

The page is then on port 8072 of your machine.

## Technical details

- **Thresholds:** work in progress is stalled after more than 5 days without an update, slipping past twice the estimate, and poorly scoped after 3 re-scopes or with no acceptance criteria. Blocked work counts after 3 days, and ready work with no owner after 7.
- **Release gate:** hold when runs differ by more than 10 points, ship when the lower end of a 95% interval beats today's rate, otherwise keep the current version. No prompt is run here.
- **Without a model:** the page shows template text and says so.
- **Privacy:** there is no sign-in. The page sends a random session id, and old sessions are dropped as new ones arrive. With a model set, the request carries a visitor address.
- **Audit:** drafts and sends are logged, and refused sends are not.
- **Limits:** a restart clears the state. Some broken model replies end in a server error.
