# Release Gate for Software Design Decisions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://architecture-review-board-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before software ships, a senior architect has to know that each design was thought through,
protects private data and was checked by a person. This app reads a short table of designs,
lists what is missing and lets a named person approve a simulated fix.

**Live demo: [architecture-review-board-gate.demo.tanglement.ai](https://architecture-review-board-gate.demo.tanglement.ai)**

The sample program and its designs are invented.

![The sample designs with their findings in priority order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/architecture-review-board-gate/docs/main.webp)

## Try it

1. Press **Analyze the sample**. Nine findings appear, highest priority first. Press **Explain** on a card to read an explanation and where it came from.
2. On the order-orchestration spike, type a name in the **approver name** box, press **Approve**, then **Apply (simulated)**. The finding goes away, and the **Audit** tab shows two entries.
3. On the partner-edi-integration card for missing sign-off, press **Approve**. It is refused: five workstreams (teams of work) are affected, so a change board has to decide.
4. Choose **Edge cases: exact limits, Change Board threshold** in the list and press **Analyze the sample**. A release touching four workstreams is blocked too.
5. Open **Eval** to see the rules scored against stored answers.

## Screens

| Screen | What it does |
|---|---|
| Findings | Each problem with its priority, proposed fix and buttons |
| Data | The rows the rules read |
| Audit | Approvals, rejections and applied fixes, chained by hash |
| Eval | Scores for the rules and a re-check of the fixes |
| Bring your data | A box for your own list of designs in JSON |

## How the AI is kept honest

A model is optional. It writes the explanation of a finding. Code finds the problems.

- **Six written rules decide the findings.** They look at options compared, performance and safety targets, regulated data, designs made by an AI agent, sign-off and a rollback plan. Limit: the rules trust the row. No design document is read, and the text "no" in a yes-or-no field counts as yes.
- **The model's numbers are checked.** A reply with a run of digits that is not in the text sent to the model gives way to a template. Limit: numbers spelled in words pass, as does a known number used wrongly.
- **A fix waits for approval.** Applying a finding that nobody approved is refused. Limit: the approver's name is free text and is not verified.
- **A wide release is not approved here.** A missing sign-off on a release with four or more workstreams is refused approval. Limit: the count comes from the row, and two rows with one name are judged by the first that has the finding.

![An approved fix recorded in the audit list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/architecture-review-board-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Six rules]
  R --> F[Findings]
  F --> S[Session: approve, apply, audit]
  F -.-> M[Model gateway, optional]
  M -.-> N[Number check or template]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | one static HTML file with inline script |
| Model | optional, over HTTP to a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No keys.

```bash
cd projects/architecture-review-board-gate
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m arbgate.evaluate
uvicorn arbgate.api:app --port 8030
```

Then open that port. The evaluation rewrites `eval-report.md` and exits with status 1 if a score misses its floor.

## Technical details

- **Privacy:** there is no database. Sessions are held in memory, up to 200. A gateway receives the rule's title and meaning, the design's name, the facts, the fix and the visitor's address.
- **Input:** a list of more than 500 designs is refused.
- **Priority:** the rule's severity times ten, plus the workstream count for a missing sign-off.
- **Fixes:** a fix changes values in the list only. Before it is applied, the rules run again, and it is refused if the finding would stay or a new one would appear.
- **Explanations:** up to 30 for each analysis. A model reply with null content causes a server error.
- **Data:** three sample lists with hand-written expected findings. The evaluation calls no model.
- **Not included:** reading design documents, accounts, a real release pipeline or saved records.
