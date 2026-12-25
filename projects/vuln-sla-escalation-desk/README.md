# A deadline desk for security findings

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vuln-sla-escalation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small security team gets findings from many places and cannot fix them all at once. This
page ranks them by how likely they are to hurt, gives each an owner and a deadline, and shows
who should hear about it when the deadline gets close or passes.

**Live demo: [vuln-sla-escalation-desk.demo.tanglement.ai](https://vuln-sla-escalation-desk.demo.tanglement.ai)**

The company, findings, teams and closed-ticket history are invented. No real system is touched.

![The queue of findings ranked by priority, with owners and deadlines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vuln-sla-escalation-desk/docs/main.webp)

## Try it

1. Click the top row of the queue. The panel shows the priority, the reasons for it and the score parts.
2. Press **Write escalation message**, then **Show a bad draft being caught**. The second one shows a scripted bad draft being rejected, with the reason.
3. Press **Jump ahead 7 days**. Deadlines pass. Late urgent findings escalate to the Head of Security and are marked as audit exceptions.
4. With a finding selected, press **Owner says fixed**: it stays open. Press **Rescan confirms**: it closes.
5. Press **Report that tries to steer the AI**, then **Triage this report**.

## What it does

| Part of the page | What it does |
|---|---|
| Posture | Counts of overdue, due soon, urgent internet-facing and exception findings, plus share and days-to-fix figures |
| Queue, most urgent first | Open findings by priority and score, closed ones at the bottom |
| Finding panel | Reasons, score parts, who it escalates to, a drafted message, **Owner says fixed** and **Rescan confirms** |
| Researcher report intake | Reads a free-text report and proposes priority, owner, deadline and a reply |

## How the AI is kept honest

- **A score in code sets priority.** It adds points for known exploitation, reachable code, internet exposure, data at stake and about half the severity score. Exploit points are cut to a quarter, rounded down, when the code is not reachable. The limit: the weights are a starting point and were not tuned on real incidents.
- **A drafted message is checked before it shows.** A draft is replaced with a template if it holds digits that are not in the facts sent to the model, or a phrase such as "has been fixed" written with single spaces. The limit: "We fixed it" passes, so do spelled-out numbers, and a right number used wrongly passes too.
- **The more serious reading wins.** For each field of a report, the higher reading is kept. The limit: the rules are simple. A report that mentions "same Wi-Fi" is read as not reachable from the internet, unless the model says otherwise.
- **An owner's claim does not close a finding.** Only the rescan action marks it closed. The limit: the rescan is a button on the page, not a real scanner.

![The researcher report intake after a report is triaged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vuln-sla-escalation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: score, deadlines, checks]
  E --> D[(Sample findings in data.py)]
  A --> G[gateway.py]
  G -.->|optional| M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional chat completions endpoint, else template and keyword rules |
| Data | Invented, in Python. The page holds the simulated day and the claimed and closed ids |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/vuln-sla-escalation-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn slaesc.api:app --port 8000    # http://127.0.0.1:8000
```

Set `LLM_GATEWAY_URL` to use a model at `/v1/chat/completions` there. The request sends no API key or model name. Without it, or when the endpoint does not answer, the template and keyword rules do the work and the page says so. A malformed address or an oddly shaped reply can fail the request.

## Technical details

- **Tiers and deadlines:** P1 from 75 points with 3 days, P2 from 55 with 14, P3 from 30 with 45, P4 below that with 90.
- **Escalation:** at 60% of the deadline the owner's lead is named. Past it, P1 and P2 go to the Head of Security, and P3 and P4 to the owner's manager. The page shows this; it sends no messages.
- **Closing figures:** the days to fix and the share within deadline include invented tickets from last quarter. A closed finding keeps ageing as you jump ahead, which shifts them.
- **Privacy:** with a model set, report text, finding facts and a visitor id are sent to its endpoint. The app does not store report text.
- **Not included:** real scanner feeds, ticketing, a database, sign-in or rate limits.
