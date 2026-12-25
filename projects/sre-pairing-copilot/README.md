# SRE pairing desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sre-pairing-copilot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The engineer on call has to say what broke, whether releases should stop, and what to look at
first. This desk works those out from an incident, a Java memory log or an infrastructure
change, and lets a small language model add a sentence.

**Live demo: [sre-pairing-copilot.demo.tanglement.ai](https://sre-pairing-copilot.demo.tanglement.ai)**

All services, tenants and logs are invented, and the prices are assumed list prices.

![An incident with its facts, timeline and release decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sre-pairing-copilot/docs/main.webp)

## Try it

1. Open the live demo. **Errors right after a release** is already analysed, and the release decision is to freeze. Press **Loud 404s from a scanner** and the desk finds no customer impact.
2. Open **2. JVM triage**, press **Heap that never comes back down**, then **Analyse**. A suspected leak appears among the findings. With the model on, the answer can be slow.
3. Press **Requests pile up behind one lock**, then **Analyse**. Eight threads are blocked on one lock.
4. Open **3. Infrastructure PR review**, press **New ECS service and its role**, then **Review**. The verdict is to request changes. Press **Scoped role with its alarm**, then **Review**, and it approves.
5. Open **4. Eval** to see precision and recall for the kinds of finding in its cases.

## Screens

| Screen | What it does |
|---|---|
| Incident to postmortem | Facts, timeline, error budget, release decision and a draft postmortem |
| JVM triage | Reads a G1 garbage collection log or a thread dump |
| Infrastructure PR review | Reads a Terraform diff for access, alarm, cost, network and secret problems |
| Eval | Scores the rules on labelled cases and shows a pass or fail gate |

## How the AI is kept honest

- **The findings come from code.** Burn rates, pause figures, lock owners and diff findings are computed before any model is asked. The rules are narrow, so a clean result is not proof that nothing is wrong.
- **The summary sentence is screened.** A sentence is replaced by a template if it has a digit, is under 20 or over 260 characters, or lacks the letters that start the service name. Its stated cause and any number written as a word are not checked.
- **A look first pick must name a real finding.** If the model names no listed id, the first finding in the code's list is used. The reason it gives is not checked, and is cut to 160 characters.
- **The result does not need the model.** With no gateway set, or on a server error or timeout, the code's own results are still shown. Some malformed replies still fail the request.

![A Terraform diff review with its findings by severity](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sre-pairing-copilot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Incident rules]
  A --> J[JVM rules]
  A --> T[Diff rules]
  S[Seeded scenarios] --> I
  A -.optional.-> G[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI, served by Uvicorn |
| Page | One static HTML file |
| Model | A gateway named by `LLM_GATEWAY_URL`, optional |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer. The server listens on port 8030.

```bash
cd projects/sre-pairing-copilot
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Incident rules:** onset is three minutes in a row above five times the baseline error rate, and above 1%. A page needs a burn rate of 14.4 over both 5 and 60 minutes. Releases freeze under 25% of the error budget, and the spend before each incident is assumed.
- **Cause:** a deploy or config change on the first service in the 15 minutes before onset means a change. Otherwise the error codes and the tenant mix decide.
- **Memory log:** unified logging G1 pause lines, at least five of them.
- **Diff review:** it looks for added resource blocks and the added lines after each one. The autoscaling check searches the whole diff.
- **What the model is sent:** for the summary, the service and the cause. For the pick, up to six findings, each cut to 110 characters, not the whole paste. The visitor's address goes along as an id.
- **Data:** five seeded scenarios. The server has no database.
- **Eval:** the cases were written alongside the rules, so they guard against regressions and do not show coverage of real traffic.
