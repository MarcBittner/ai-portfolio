# Process to BPMN, improved from the log

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://process-to-bpmn-improvement-loop.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Whoever runs a business process needs to know where it stalls and whether a change would help.
This app drafts a workflow from plain sentences, reads a simulated production log, proposes
changes with their evidence, and replays each approved change to estimate the gain.

**Live demo: [process-to-bpmn-improvement-loop.demo.tanglement.ai](https://process-to-bpmn-improvement-loop.demo.tanglement.ai)**

The processes, logs and people are invented.

![An insurance claim process drawn as a diagram, with checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/process-to-bpmn-improvement-loop/docs/main.webp)

## Try it

1. With "Insurance claim intake" loaded, press **Generate BPMN**. A diagram appears with eight checks. **Download .bpmn** saves the file.
2. Tick **Let the model classify the steps (slower, labelled)** and generate again. When it labels steps, a tag says how many. Then untick it and generate again.
3. Press **2 · Improve from the log**, then **Load and mine the log**. The log has 600 simulated cases, and three proposals appear.
4. Press **Approve** on "Check completeness right after 'Customer submits claim with photos'". Mean cycle time goes from 528 to 414.2 minutes. Press **Reject** on another and the figures stay.
5. Press **3 · Eval and gate**, then **Run eval**. Then press **Break the parser, run again** and the gate fails.

## Screens

| Screen | What it does |
|---|---|
| 1 · Describe and generate | Three samples or your own text, the diagram, checks on the XML and a plain-words summary |
| 2 · Improve from the log | Per-step waits, redo and approval rates, proposals, replayed figures and an audit trail |
| 3 · Eval and gate | Pass or fail checks, step labelling per kind, and mining results |

## How the AI is kept honest

- **Order and decisions come from rules.** The model can label and rename steps and write short text. Limit: with its labels, a person's task can become a system task, and the proposals and figures change.
- **The model's summary and reasons get a digit check.** Text that fails it is replaced by a template. Limit: the match is rough, so a number that is part of a larger one passes, step names are not checked, and a wrong order of steps passes.
- **A person decides each change.** Nothing applies before **Approve**. Limit: the audit trail does not record who, and after mining again you should generate anew before deciding.
- **The miner reads only the log.** Proposals follow fixed thresholds. Limit: the log comes from a simulator, and each proposal prints the assumption behind it.

![Proposed changes with evidence and the replayed gain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/process-to-bpmn-improvement-loop/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Plain sentences] --> P[Rule parser]
  M[Optional model] -.->|step labels| P
  P --> B[BPMN XML, checks and diagram]
  S[Seeded simulator] --> L[Event log]
  L --> X[Miner]
  X --> R[Proposals]
  R --> A[Person approves or rejects]
  A --> B
  A --> G[Replay and gain]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Workflow | BPMN 2.0 XML with Zeebe extensions, built and checked with the standard library |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Page | Static HTML and a script, state held in server memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn procloop.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` first to enable the model.

## Technical details

- **Proposals:** they apply to a person's steps. Escalation needs a mean wait of at least 120 minutes, on a step whose waiting and work take 15% of the cycle. A completeness check needs 10% of cases coming back. Auto-approval needs 30 decisions and an amount limit that reaches 97%.
- **Approval limit:** the largest amount, in steps of 1000, at or under which approvals taken together reach 97%. Some narrow band below it may be lower.
- **Replay:** the changed process runs on a different seed, with the log's timings for the steps found in it. The assumptions printed with proposals include a 4x faster pickup after an alert and an 80% catch rate for the completeness check.
- **Your own text:** there is no production log for it, so it cannot be mined.
- **Eval:** its labelled steps were used while writing the rules, so it guards against regressions and does not measure new text.
- **Privacy:** there is no sign-in. Up to 200 sessions are kept in memory.
- **Not included:** deployment to a Camunda cluster, and a real production log.
