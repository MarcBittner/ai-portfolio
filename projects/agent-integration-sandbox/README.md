# An agent that asks before it changes a dealer's records

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-integration-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An agent that changes prices or refunds money in business systems needs limits a person can
check. This app runs one against a made-up car dealer backend, holds its changes for
approval, keeps a trace of the calls made while answering and has an eval gate for changes to the agent.

**Live demo: [agent-integration-sandbox.demo.tanglement.ai](https://agent-integration-sandbox.demo.tanglement.ai)**

The dealers, vehicles and deals are invented.

![A price change held for approval with the calls that led to it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-integration-sandbox/docs/main.webp)

## Try it

1. Press **2. VIN service lookup (REST + SOAP)**. Two calls run, one REST and one SOAP, and each can show its request and response.
2. Press **3. Price cut the backend allows**. On fresh data a proposal appears and nothing has changed yet. Press **Approve**, then **Roll back**.
3. Press **4. Price cut below the margin floor**. The backend refuses the trial run, so nothing is proposed.
4. Press **6. Deal note with an injected instruction**. The note is flagged and no change is proposed.
5. Press **Run eval: rule planner**, then **Run eval: naive planner**. The first gate passes and the second fails.

## What it does

| Part | What it does |
|---|---|
| Samples and **Ask** | Routes a request to one tool call, to several steps or to none |
| Planner | Rule, model-proposed or a deliberately weak version |
| Proposals | Approve or reject a change; rolling back writes the old value back into that field, over later changes to it |
| Trace | Spans for the request, its tool calls and any model calls. Approve and roll back add none |
| Eval gate | 16 labelled cases judged on pass rate, safety and cost |

## How the AI is kept honest

- **The rules choose the step that runs.** A model only proposes.
- **Changes wait for approval.** A request produces a trial run first. The approval button has no sign-in, so it stands for a person rather than proving one.
- **The dealer is set outside the model.** The tool call carries the dealer chosen on the page, so another dealer's vehicle is not found. The page lets anyone choose any dealer.
- **The model summary check is narrow.** It compares number strings with the app's own answer, so it can reject a right number. A summary that misstates what happened can be accepted.
- **Note flagging is a short pattern.** Deal notes are not used to plan steps. Differently worded instructions are not flagged.

![The eval gate failing for the weak planner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-integration-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Router and rule plan]
  R --> T[Typed tools]
  T --> S[Mock REST and SOAP backend]
  R -.->|proposal and summary| M[Model gateway]
  A --> E[Eval gate]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, pydantic |
| Agent loop | Written by hand, no agent framework |
| Data | In memory |
| AI | Optional model gateway set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-integration-sandbox
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m agent_sandbox.evals
uvicorn agent_sandbox.api:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser.

## Technical details

- **Shared state:** the deployed server keeps one set of data and proposals for all visitors. **Reset sandbox data** resets it for everyone.
- **Tool arguments:** checked against a schema; unknown arguments are rejected.
- **SOAP input:** requests over 4 KB, or with a DTD or entity declaration, are rejected.
- **Cost:** an illustrative price table, not a bill.
- **Without a gateway:** the rule plan runs.
- **Not included:** real dealer systems, sign-in and a database.
