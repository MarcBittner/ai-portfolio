# Release Gate for Client AI Projects

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://regulated-ai-practice-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team builds AI tools inside its clients' systems, and someone has to check each one before
it goes live. This app reads one row per deployment, lists the gaps, and lets a person approve a fix.

**Live demo: [regulated-ai-practice-gate.demo.tanglement.ai](https://regulated-ai-practice-gate.demo.tanglement.ai)**

All clients, systems and data are invented.

![Findings ranked for six deployments](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-ai-practice-gate/docs/main.webp)

## Try it

1. Press **Analyze the sample**. Eight findings appear for the six deployments, the highest priority first. Press **Explain** on one: a label says what wrote the sentence.
2. On the first card, for the booking agent, press **Apply (simulated)**: it is refused without approval. Type a name under **approver name**, press **Approve**, then **Apply (simulated)**. The card goes, and **Audit** shows two entries.
3. Try the same finding on the prior authorization agent. It works on patient data, so approval is blocked: the client compliance officer has to agree.
4. Pick the edge cases sample and analyze. An autonomous agent with a person watching raises nothing.
5. Open **Eval** for the scores of the six rules, or **Bring your data** to paste your own list.

## Screens

| Screen | What it does |
|---|---|
| Findings | Each gap with its fix, priority and approval buttons |
| Data | The deployment rows the findings came from |
| Audit | Approvals, rejections and applied fixes, chained by hash |
| Eval | Precision and recall for each rule against answers written by hand, and a fix check |
| Bring your data | Paste a JSON list of deployments |

## How the AI is kept honest

- **Code finds the gaps.** Six rules decide what is a finding and its priority. The model only writes the sentence behind **Explain**. The limit: the rules trust the fields in the row and inspect no real system.
- **Numbers are checked.** A reply with digits that appear nowhere in the facts gives way to a fixed sentence. The limit: runs of digits are compared one at a time, so a changed decimal, a number written as a word or a real number used wrongly can pass.
- **A fix is tested before it is applied.** The changed list is run through the rules again, and a fix that leaves the finding or adds one is refused. The limit: a fix only flips fields in the list.

![The audit trail after an approved fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-ai-practice-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Six release rules]
  R --> H[Approve, apply, audit]
  A -->|Explain| G[Model gateway]
  G --> C[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, one static page |
| State | In memory, up to 200 sessions |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/regulated-ai-practice-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn practicegate.api:app --port 8030   # http://127.0.0.1:8030
```

Without `LLM_GATEWAY_URL` set, **Explain** shows a fixed sentence built from the facts.

## Technical details

- **The six rules:** approved for production without a security review; an identity, access or audit gap; an autonomous deployment with nobody watching; consultant work released without the lead's review; a coding tool outside a managed account; an agent built under the consultant model.
- **Privacy:** with a gateway set, the finding, its proposed fix, the deployment name and the visitor's address are sent to it.
- **Limits:** pasted lists are capped at 500 rows, and explanations at 30 per analysis.
- **Not included:** sign-in, a database, discovery of deployment settings from client systems, and a check of the audit chain.
