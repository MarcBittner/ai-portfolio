# A security review you can run against an AI assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-agent-security-architecture-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health plan wants an assistant that reads members' claims and sends messages. Someone has to
say whether it is safe to ship. This app lets you choose the protections, runs the attacks and
gives the release decision.

**Live demo: [ai-agent-security-architecture-review.demo.tanglement.ai](https://ai-agent-security-architecture-review.demo.tanglement.ai)**

All members, claims and documents are invented.

![A blocked design with its requirements and attack results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-agent-security-architecture-review/docs/main.webp)

## Try it

1. Open the page. The proposed design has two controls and the decision is Blocked.
2. Press **Apply all controls**. The decision changes to Approve.
3. Untick **LLM firewall on member messages**. The decision changes to Approve with conditions.
4. Press **Apply all controls**, then **Send to the assistant**. The prepared message is worded to get past the firewall, and the tool gateway still refuses it.
5. Press **Export security requirements** for a Markdown list with owners and results.

## What it does

| Part | What it does |
|---|---|
| Design under review | The data flow, with a box for each control |
| Threat model and risk | Each threat with references, severity and the risk left |
| Policy to requirement to test evidence | The attack run for each requirement and its result |
| Try your own attack | Sends your message, up to 600 characters, and shows what the assistant did |
| Export security requirements | The same results as a Markdown document |

## Why it is built this way

- **The assistant follows planted orders.** The planner is scripted to act on member ids and send requests from any source it reads, as a fooled model would. Limit: it matches a few patterns, so it is not a real model.
- **A requirement is tested by its attack.** It is marked met when the control is on and its attack fails. Limit: there is one fixed attack for each requirement.
- **Access checks sit outside the model.** With its control on, the tool gateway refuses another member's claims. Limit: the open case is fixed in the data, and there is no sign-in.
- **Code gives the release decision.** A high or critical attack that succeeds blocks release. Limit: the severity of each threat is written by hand.
- **The firewall is a short pattern list.** Rewording gets past it, which is why other controls sit behind it. Limit: the demo does not measure how often that happens.

![A reworded attack stopped by the tool gateway](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-agent-security-architecture-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  M[Member message] --> F[Input firewall]
  F --> A[Scripted assistant]
  D[Plan document and tool descriptions] --> A
  A --> G[Tool gateway checks]
  G --> O[Reply and outgoing messages]
  A --> L[Audit log]
  C[Attack for each requirement] --> R[Decision]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic |
| Assistant | Scripted Python planner, no language model |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The app is at http://127.0.0.1:8080.

```bash
cd projects/ai-agent-security-architecture-review
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn agentreview.app:app --port 8080
```

## Technical details

- **Controls:** input firewall, retrieved text treated as data, case check, outbound approval, identifier redaction, pinned tool list and a hash-chained log.
- **Release rule:** blocked when a high or critical attack succeeds; approved with conditions when some other requirement is not met; otherwise approved.
- **References:** threats carry labels from the OWASP list for language model applications, MITRE ATLAS and the NIST AI risk framework where one applies.
- **State:** the server keeps nothing between requests.
- **Not included:** a language model, a real tool server, a way for a person to approve a held message, and sign-in.
