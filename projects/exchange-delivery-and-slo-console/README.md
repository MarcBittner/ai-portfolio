# Stop a bad release early, then find out why the alarm rang

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://exchange-delivery-and-slo-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

This console shows
a new version going out in small stages and being pulled back when it misbehaves. It also traces
an alarm to a likely cause and asks a person before acting.

**Live demo: [exchange-delivery-and-slo-console.demo.tanglement.ai](https://exchange-delivery-and-slo-console.demo.tanglement.ai)**

Telemetry is invented and actions are simulated.

![A release stopped at its second stage, with the exposure figures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exchange-delivery-and-slo-console/docs/main.webp)

## Try it

1. The page opens on **Safe rollout** and runs a matching engine release. It passes at 1% of traffic, fails a speed check at 5% and is rolled back. The screen counts 4,000 orders exposed at the failing stage, against 280,000 for a release to everyone undone by hand.
2. Press **Edge release that only fails under real load**. It gets through 1% and 5% and is stopped at 25%.
3. Open **Incident agent** and press **Investigate**. The checks appear one by one, each with an evidence link, then a cause, a runbook section and a proposed action.
4. Press **Approve** with the name box empty. It is refused. Type a name and press **Approve** again. The action is marked as run, in simulation, and the audit log gets a line.
5. Press **Draft postmortem** for a written account with a timeline and follow-up tasks.

## Screens

| Screen | What it does |
|---|---|
| Safe rollout | Sends a version out in stages and checks speed and errors at each one |
| Incident agent | Tests possible causes of an alarm, proposes an action and drafts the write-up |
| Terraform plan review | Flags risky changes in a planned change to the cloud setup |
| Eval | Scores the code against stored answers |

## How the AI is kept honest

- **Code decides the outcome, and the model only rewords it.** The **Explain with model** button sends facts the code computed. A reply is turned down if it is over 600 characters, holds plain digits that are not in the facts, or uses a word on a short blame list. Limit: numbers written as words pass, the blame list is easy to get around, the meaning is not checked, and a reply of an unexpected shape can end in a server error.
- **Each agent step carries an evidence link.** The link runs a read-only function for that evidence again. Limit: some checks also read a series that is not linked, and the link follows the incident picked in the list.
- **The agent can end with no action or no cause.** A test alarm during planned maintenance ends in no action. An unexplained slowdown ends as inconclusive, because no cause scores 0.7 or more. Limit: there are six causes it knows, with weights set by hand.
- **A proposed action needs a name before it runs.** The server refuses a name under two characters and, while it holds that browser session, a second decision on the same action. Each log entry carries a hash that includes the one before. Limit: the name is not checked against anyone, two dots pass, nothing verifies the hashes, and the log is lost on restart.
- **A release rolls back at the first stage that fails a speed or error check.** These compare the new version with the old one and with fixed ceilings. Limit: too few orders to judge does not stop a release, and the figures come from made-up curves with noise.

![The incident agent with its conclusion, the runbook and the action waiting for a name](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exchange-delivery-and-slo-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Rollout gates]
  A --> I[Incident agent]
  I --> T[Read-only tools on generated telemetry]
  I --> K[Runbook search]
  A --> P[Plan review rules]
  A --> L[Audit log in memory]
  A -->|facts| M[Language model, optional]
  M --> C[Reply checks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | one static HTML file with an inline script |
| AI | a chat completions server at the base address in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn exdelivery.api:app --port 8052
```

Without a model, the text is written by code. To use one, set `LLM_GATEWAY_URL` before the last command. The request carries no key and no model name.

## Technical details

- **Rollout:** a staged release goes through 1, 5, 25, 50 and 100% at 20,000 orders a minute. The other type replays traffic on a copy, then switches fully.
- **Scoring:** a cause's score is the share of its support weight that holds, and some checks rule a cause out.
- **Privacy:** no accounts. When the model is asked, it gets the facts for that result, and the visitor's address goes along as a header.
- **Eval:** `python -m exdelivery.evaluate` runs 35 generated incidents (7 kinds, 5 of each), the rollouts and two plan reviews, then rewrites `eval-report.md`. Passing does not show accuracy on real incidents.
- **Write-up:** the "What went well" list is fixed text.
- **Limits:** no real cluster or queue is touched.
