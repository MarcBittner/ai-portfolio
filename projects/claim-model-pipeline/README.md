# Claim Model Release Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-model-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A model that reads injury claim notes is about to change, and a worse version can look fine
on average. This app runs the checks a change must pass before a second person promotes it.

**Live demo: [claim-model-pipeline.demo.tanglement.ai](https://claim-model-pipeline.demo.tanglement.ai)**

The notes, releases, access plans and traffic figures are invented.

![A blocked release with the per-field scores](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-model-pipeline/docs/main.webp)

## Try it

1. **Drug list cleanup** is already selected. Press **Run pipeline**. The release is blocked: opioid recall drops to 47.8%, while the other three fields hold.
2. Press **Investigate**. A table shows which tools were read and who chose each one, with a short summary below.
3. Press **Quick fix for AccessDenied**, then **Run pipeline**. The access scan fails on a wildcard permission and an open port. Press **Longer extraction prompt** and run it: it is rolled back at 25% of traffic.
4. Press **Wider surgery phrasing**, run it, then press **Approve**. The name is the author's, so it is refused. Change it to lee and approve again.
5. Press **Read note**. The rule extractor reads a note, and a model reads it beside the rules when a gateway is connected.

## What it does

One screen with four parts:

| Part | What it does |
|---|---|
| Pick a change and run the gates | An access and network scan of a Terraform plan, a scored evaluation and a staged canary, in that order. The first failure stops the line |
| Ask the agent why | Opens read-only tools and sums up the release. A model can pick the tool and word the summary; rules do both otherwise |
| Promote | An approval under a name other than the author's, written to a change record |
| Let the live model read one note | Model and rules side by side, with a note to review when they differ |

## How the AI is kept honest

- **Code decides each gate.** The model investigates and explains, and its tools only read. There is no sign-in, so the approval call itself is open to anyone who can reach the app.
- **Fields are scored one by one.** A field fails if accuracy drops more than 2 points, or recall on yes answers is under 95%. The labelled set is 40 short made-up notes.
- **A model summary gets a number check.** Some new numbers get it thrown away for a rule-written one. It compares digit groups only, so a wrong or rearranged figure can pass.
- **A note reply is checked against a schema.** A reply with an unknown body part name or a missing yes or no is not used, and the page flags the note. Some malformed replies fail the request instead, and a reply that fits can still be wrong.

![A release investigated by the agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-model-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  C[Command line] --> P[Gate functions]
  A --> P
  A --> I[Investigator]
  I --> T[Read-only tools, also served over MCP]
  T --> P
  I --> G[LLM gateway, optional]
  A --> G
  A --> L[(Change record in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| State | In memory, no database |
| AI | Optional chat completions gateway, set with `LLM_GATEWAY_URL` |
| Extras | A GitLab pipeline file and a Terraform policy module, neither run by the app |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. No keys. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn claimpipe.api:app --port 8000
```

Then open http://localhost:8000. `python3 -m claimpipe.cli eval --release opioid-regression` exits 1.

## Technical details

- **Canary rule:** the candidate fails if its error rate is more than 1 point above 0.8%, or p95 is over 1.25 times 900 ms. The measurements are fixed sample data.
- **Access scan:** a few fixed checks on the plan for wildcard permissions and open ports. It is not a full Terraform scanner, and risky plans can pass.
- **Model under release:** the versions are keyword rules standing in for a model, so the scores repeat exactly.
- **Change record:** hash-chained, keeps at most 200 entries, cleared on restart. Visitors share it and see recent approver names.
- **Privacy:** with a gateway set, a note you type and your address go to it.
- **Gateway:** no key or model name is sent. With no gateway, rules do the work. Some gateway errors and unexpected replies can fail the request.
- **Not included:** AWS calls, real deployment or real traffic.
