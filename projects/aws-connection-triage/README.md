# Find out why a cloud connection fails, with the log lines to prove it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-connection-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

"The connection fails" can mean a firewall rule, a certificate or a partner's network. This app
reads the logs, tests one explanation at a time, names the failing resource and its owner, and
proposes a fix that waits for a person to approve it.

**Live demo: [aws-connection-triage.demo.tanglement.ai](https://aws-connection-triage.demo.tanglement.ai)**

The payments platform and all its logs are invented. Nothing here touches a cloud account.

![A finished investigation with its evidence links](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-connection-triage/docs/main.webp)

## Try it

1. Open the page. The first incident is investigated as you watch. Click the first evidence link under the verdict to jump to that log line.
2. Under **Proposed changes**, the option that opens the database to 0.0.0.0/0 is blocked. Press **Approve** on the first option, then **Apply (simulated)**.
3. Pick **vpn_mtu**. It reads the packet capture, finds that large segments never shrink, computes a smaller segment size and drafts a note to the partner.
4. Pick **healthy**. Six explanations are rejected, the verdict is no fault and no change is proposed.
5. Press **Rewrite with the model**. The page shows a rewrite from the model or keeps the built-in text.

## What it does

| Part | What it does |
|---|---|
| Incident | The steps tried, the verdict, evidence lines, proposed changes and summary |
| Eval | Scores the investigator on 70 generated cases |
| Audit | Lists proposals, approvals and simulated applies for the page's session |
| MCP | Offers the six checks, the raw evidence and a control lookup to other tools |

## How the AI is kept honest

- **Code decides the cause.** Six parsers each test one explanation, and the first one the evidence supports is named. Limit: the order depends on the type of symptom, and later explanations are not tested.
- **The model only rewrites the summary.** Its text is dropped if it has digits 0 to 9 not found in the facts, title or incident id, or lacks the resource name. Limit: numbers in words and wrong reasoning pass, and with no fault there is no resource to require.
- **Some risky fixes are blocked by rules.** The rules read the diff and the list of changes. Limit: they are a short list matched to the proposals here, and an IPv6 rule open to everyone slips through.
- **Apply waits for approval.** The server refuses to apply an action that is not approved. Limit: there is no sign-in.

![A blocked change and an approved one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-connection-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Incident generator]
  G --> I[Investigator and checks]
  I --> C[Change rules and approvals]
  A --> N[Summary check]
  N -->|rewrite| M[Model gateway, optional]
```

The checks are also served over MCP, a protocol that lets other programs call tools. No listed tool changes anything.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with an inline script |
| Model | optional chat-completions gateway, set by `LLM_GATEWAY_URL` |
| Container | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/aws-connection-triage
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m awstriage.evaluate
.venv/bin/uvicorn awstriage.api:app --port 8000
```

## Technical details

- **Incidents:** seven kinds, six with one injected fault and one healthy. Each has scanner noise, so counting rejects alone is not enough.
- **Eval:** 10 seeds of each kind give 70 cases, with 8 measures and a pass mark of 0.95. The data and the checks were written together, so this catches regressions and says nothing about real networks.
- **Controls:** findings are mapped to SOC 2 criteria as a worked example, not an audit opinion.
- **Privacy:** there is no sign-in. With a gateway set, the computed facts go to it, with a visitor address or session id if the request has one. At startup it is asked for summaries, unless `PREWARM` turns that off.
- **State:** the approval records live in memory, for up to 200 sessions.
- **Limits:** a gateway reply of an unexpected shape can make the rewrite request fail.
- **Not included:** no real cloud access and no real logs.
