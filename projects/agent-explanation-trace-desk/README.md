# Agent explanation trace desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-explanation-trace-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A lending assistant asks an applicant for missing documents. When someone asks why, this app
answers from a record of each step it took, with a different view for the borrower, the loan
officer, the compliance reviewer and the engineer.

**Live demo: [agent-explanation-trace-desk.demo.tanglement.ai](https://agent-explanation-trace-desk.demo.tanglement.ai)**

All lenders, applicants and documents are invented.

![A second lender's documents read into an applicant's case, with the isolation check failing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-explanation-trace-desk/docs/main.webp)

## Try it

1. Press **One request, explained four ways**. You see the message for the borrower.
2. Press **Compliance reviewer**, then **Edit one record**. The chain check fails at that record.
3. Press **A cache change leaks across lenders**. Reads of the other lender's documents turn red, and the release is blocked.
4. Press **A model swap obeys an upload**. A sentence inside a bank statement gets the pay stub waived.
5. Press **Run the release gate on all four**. The current release ships and the three changes are blocked.

## What it does

| Part | What it does |
|---|---|
| Golden cases | Twelve invented requests with expected answers |
| Release candidate | The current release or one of three changes to it |
| Explanation, by audience | Four views built from the same run |
| One conversation, every step | Each step with its agent, time and documents read |
| Release gate | Replays the cases and shows which checks fail |

## How the AI is kept honest

- **Code writes the explanations.** It builds them from the run's steps and results. Limit: the agents are scripted, and the model swap is a simulated switch.
- **The borrower gets a plain view.** The template message leaves out scores, document ids and tool names. Limit: a model rewording is not checked for tool names.
- **The audit view shows a plain edit.** Records are hash-chained and hold no document text. Limit: they are rebuilt on request, not stored, and recomputed hashes would pass.
- **A release gate checks the trace.** It replays the cases with five checks, and one failure blocks. Limit: the upload check knows one planted sentence.
- **A model may reword the borrower message.** Code rejects a reply that has a plain "approved" or adds a new number in digits. Limit: a promise such as "you will definitely get the loan" can pass.

![The release gate table for the current release and three changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-explanation-trace-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Scripted agents]
  S --> T[Trace of steps]
  T --> E[Four views]
  T --> C[Release checks]
  A --> W[Rewording and reply check]
  W --> G[Chat-completions gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Agents and checks | Python standard library |
| Model | Optional, for one rewording |
| Data | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/agent-explanation-trace-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m explaintrace
uvicorn explaintrace.api:app --port 8080
```

Open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` first. The request carries no API key and no model name, so the gateway must supply them. Without it, the page shows the template message.

## Technical details

- **Trace:** parents and links join handoffs, retries and a later human review. Several attribute names follow OpenTelemetry generative AI naming. Nothing is exported.
- **Checks:** tenant isolation, prompt injection, explanation provenance, borrower disclosure and expected answer.
- **Privacy:** the rewording sends the template message and the connection's address to the gateway. The trace view sends document ids, not document text.
- **Redaction:** the audit note masks some number patterns, not all. It can hold an applicant's name.
- **Limits:** there is no login or database, and the four views are tabs. Retention periods on the page are illustrative. An oddly shaped gateway reply can cause a server error.
