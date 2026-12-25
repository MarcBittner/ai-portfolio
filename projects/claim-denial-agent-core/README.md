# Claim Denial Agent Core

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-denial-agent-core.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Billing teams lose money on denied insurance claims, and each customer tends to work them
in its own way. This app turns those one-off workflows into one core of typed steps with small
per-customer settings, then drafts appeals.

**Live demo: [claim-denial-agent-core.demo.tanglement.ai](https://claim-denial-agent-core.demo.tanglement.ai)**

Every claim, patient, payer and amount is invented, and nothing is really submitted.

![The agent trace and appeal letter for one denied claim](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-denial-agent-core/docs/main.webp)

## Try it

1. Click the CLM-1001 card, then press **Run agent**. The trace shows each step, the appeal letter appears, and the claim is submitted. If it was already submitted, the run stops as a duplicate.
2. Click CLM-1007, tick **scripted wrong model reply** and press **Run agent**. The guard blocks a threatening sentence, shows why and uses the code's own wording.
3. Open **Approvals**. Type a note for CLM-1007 and press **Approve and submit**.
4. Click CLM-1002 and run it. It stops because the appeal window has passed.
5. Open **One-offs → core** to see the shared steps, then **Eval** for the labelled results.

## Screens

| Screen | What it does |
|---|---|
| Denial desk | Pick a claim and customer settings, run it, read the trace and letter |
| One-offs → core | Three customers' workflows, the shared core and each one's differences |
| Approvals | Recent claims waiting for or given a reviewer note |
| Eval | Denial categories, guard probes, bad configs and the workflow comparison |
| Audit log | Recent entries for this page session and whether the whole chain checks out |

## How the AI is kept honest

- **Code writes the opening of the letter.** It builds the claim facts, and the model is asked for one closing sentence. It also labels a denial when the code table and keywords cannot.
- **A guard reads the model's text.** Among its checks are code shapes, dollar amounts and listed threat words, and a failure brings the code's sentence. It is pattern matching, so invented statements can pass, and so can "385 dollars".
- **A workflow pauses for a person when its approval step says so.** The limit is a setting for each customer. There is no sign-in, so any visitor can approve.
- **Repeats are checked by key.** The key is built from the claim, procedure and category, so a different label gets a different key. Keys live in memory, are shared by all visitors and can be cleared.
- **Workflow steps are checked first.** Unknown steps and out-of-range parameters are rejected. The check is narrow: a workflow with no approval step is accepted.

![A blocked model sentence, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-denial-agent-core/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> C[Classify denial]
  C --> R[Run customer workflow steps]
  R --> P[Approval queue]
  R --> M[Model sentence, then guard]
  C --> G
  M --> G[LLM gateway, optional]
  A --> L[(Audit log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| State | In memory, no database |
| AI | Optional chat completions gateway, set with `LLM_GATEWAY_URL` |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. No keys. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn denialcore.api:app --port 8000
```

Then open http://localhost:8000. `python3 -m denialcore.evaluate --gate` runs the labelled sets.

## Technical details

- **Core rule:** in the sample workflows, a step used by two or more customers is core. A step only one uses stays that customer's extension.
- **Comparison:** with no gateway, 24 runs, three workflows over eight claims, give the same step results from the core as from the one-off. It does not compare letter text.
- **Privacy:** model calls carry the denial category and tone, or the code and remark when labelling, plus an address taken from the request when there is one.
- **Gateway:** no key is sent. With no gateway the code writes the sentence. Gateway errors and unexpected replies can stop or fail a run.
- **Audit log:** entries are chained by hash. An edit without new hashes is caught; removing the newest entry is not.
- **Not included:** real payers, patient records, sign-in or a way to edit workflows in the page.
