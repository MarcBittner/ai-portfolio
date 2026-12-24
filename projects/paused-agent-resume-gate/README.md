# Paused Agent Resume Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://paused-agent-resume-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

For teams whose AI agents take real actions. Here an agent was paying approved credits to club members when its worker died. A careless restart pays some members twice, or an amount nobody approved. This app says, call by call, what may go on and what a person has to settle.

**Live demo: [paused-agent-resume-gate-demo.tanglement.dev](https://paused-agent-resume-gate-demo.tanglement.dev)**

All members, dues and systems are invented.

![A run whose worker died with three calls in flight](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paused-agent-resume-gate/docs/screenshot.png)

## Try it

1. The first screen says "The worker died with 3 calls in flight". Press **Show what a plain retry pays**: 4 members paid wrong, $64.80 too much.
2. Press **Resume run**. It settles what it can. Two actions are left for you.
3. On `LC-1103` press **Show till report**. It lists two loads of $27.90. `LC-1063` accounts for one of them, so press **It went through**.
4. On `LC-1116` the dues fell after the approval. Press **Approve** (the button shows $18.00).
5. Press **Resume run** again. The headline reads "Finished. 6 members credited once each, $194.70".

Then press **Reset sample data** and **+6 hours**. `LC-1057` moves to **Needs a person**, because the billing tool forgets keys after 24 hours.

## Screens

| Screen | What it does |
|---|---|
| This run | Each call with its verdict, the reason, what was approved and what is true now, and the trace |
| Records and policy | Edit member records and the credit policy while a run is paused |
| New run | Plan credits for another closure, approve them, and choose when to kill the worker |
| Check your own run | Paste a journal from your own agent and get the same verdicts |

## How the AI is kept honest

- **The model only reads the policy.** It returns four terms with quotes, and has no field for a member, a tool or a payment. A wrong term can still change amounts, and a changed credit needs a new approval.
- **Every term is checked.** The quote must be in the policy and the value must be in the quote. A value that disagrees with the plain rules is dropped. Where the rules find nothing, the quote is the only check.
- **It works without a model.** Plain rules read the same four terms. They know only common English phrasing. If a needed term is missing or has two values, the reading stops.
- **An approval covers exact calls.** A credit approval also covers its message. Tool, business, member and amount are compared with today's call. The approver's click carries a hash of the call they saw. The approver's own rights are not checked.
- **Uncertain calls follow the tool's own promises.** Billing drops repeats by key for 24 hours, so the same key is sent again. Messages can be looked up, so the worker asks first. The till offers neither, so a person decides. A wrong promise gives a wrong verdict.

![Two actions only a person can settle](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paused-agent-resume-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React app] --> A[FastAPI]
  A --> P[Policy reader] -.->|optional| M[Model gateway]
  P --> J[(Run journal, SQLite)]
  A -->|starts one process per resume| W[Worker]
  W --> R[Resume rules]
  A --> R
  W --> J
  W --> D[(Called systems, SQLite)]
```

## Stack

| Layer | Choice |
|---|---|
| API and worker | Python 3.11, FastAPI, Pydantic |
| Interface | React 18, TypeScript, Vite |
| Data | SQLite, one file for the journal and one for the called systems |
| Model | Optional, an OpenAI-compatible address, through httpx |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
python -m uvicorn resumegate.main:app --port 8080
```

## Technical details

- **Crash:** each resume is its own process, and the kill is a real SIGKILL. The journal and the called systems never share a transaction, so a call can land without a receipt.
- **Check and intent in one step:** records are read, verdicts taken and intents saved in one transaction. The call itself leaves after it. A lease lets one worker hold a run at a time.
- **Tenant boundary:** business data is read with the run's tenant. Another business's member number gets the same answer as an unknown one.
- **Privacy:** each browser gets its own copy of the sample, removed after about two idle hours. Journals you paste are not stored. Policy text goes to the model only when a gateway is set, and stays in your copy until it is cleared or reset.
- **Limits:** 8 runs per copy, 60 members per run, 60 model calls per hour for all visitors together. `LLM_MODEL` names the model.
- **Data:** billing, till and messages are stand-ins inside the app. The final check reads them directly.
- **Tests:** amounts and verdicts were worked out by hand. One test kills the worker at 16 points and expects every member paid once, given truthful answers from a person.
- **Not included:** sign-in, a check of the approver's rights, approver limits, tools that refuse a call, live streaming of the trace.
