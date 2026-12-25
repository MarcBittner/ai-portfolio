# Tracing late, lost or doubled events to their cause

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://event-pipeline-reliability-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a data pipeline drops, delays or repeats events, the person on call has to find where and why.
For the stage that raised the alert, this agent looks for the one component behind it, decides whether to page,
and shows each step of its working.

**Live demo: [event-pipeline-reliability-agent.demo.tanglement.ai](https://event-pipeline-reliability-agent.demo.tanglement.ai)**

The pipeline data is invented and generated in code.

![An investigated incident with its evidence cells and conclusion](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-pipeline-reliability-agent/docs/main.webp)

## Try it

1. The first incident, events dropped in the stream processor after a release, is selected. Press **Investigate**.
2. Read **Conclusion**: one producer version explains the drops, and it pages on-call. Click the evidence ids under it to jump to the step behind them.
3. Under **Proposed action**, press **Approve**. The status reads executed (simulated).
4. Pick the incident marked ★ 2, duplicate sessions, and press **Investigate**. The proposal is to pause the backfill job.
5. Pick ★ 3 and press **Investigate**. The alert is not confirmed, so there is no page and no action.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Seven incidents, stage health, numbered evidence steps with editable queries, a hypothesis board, a conclusion, a proposed action and a question box |
| Eval | Accuracy of the agent over 56 generated incidents |
| Skills and MCP | The runbook files the agent reads, and a button that lists the MCP tools |

The conclusion also offers **Draft blameless postmortem**, a text built from the evidence steps, the proposal and the runbook.

## How the AI is kept honest

- **Code picks the cause and the action.** Queries, tests and thresholds are code and runbook files. The model writes a short summary and can turn a question into a query. Limit: some thresholds are written in the code, not in the runbooks.
- **A model summary is checked before it is shown.** It is rejected if it cites no evidence step, cites a missing one as a single id in brackets, does not contain the cause value as text, or has a number the check reads and cannot find. Limit: 2 and 3 always pass, digits right after a letter or a dot are not read, the meaning is not checked, a number written as words passes, and a reply whose content is not text can end in a server error.
- **A model query's grouping and filters must use known columns.** An unknown column there is rejected, and a keyword translator writes the query instead. Limit: the column to average is not checked, and keys it does not know are dropped without a word.
- **A change waits for approval.** A proposal stays pending until someone presses a button, and a failed policy check blocks approval. Limit: there is no sign in, and approval changes nothing real.
- **The agent is scored on incidents with a known answer.** It gets all five scores right on 56 of them. Limit: they are generated with one fault each, and other seeds can miss.

![The proposed change with its preview and policy checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-pipeline-reliability-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  G[Generated events] --> I[Investigation code]
  R[Runbook markdown] --> I
  A --> I
  I -->|evidence| M[Language model, optional]
  M --> C[Checks] --> A
  A --> S[(Investigations and audit in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | one static HTML file with an inline script |
| Agent tools | three MCP tools at `/mcp` |
| AI | a chat completions server at the base address in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and bash. Run these from this project's folder.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

The app serves on port 8032 unless `PORT` is set. `./run.sh eval` rewrites `eval-report.md`. Without `LLM_GATEWAY_URL` the summary and queries come from code.

## Technical details

- **The incidents:** a 60-minute window, 40 minutes of baseline, then faults in the last 20, shorter for the false alarm. Faults include a bad release, a hot Kafka partition, a saturated Druid node, a noisy project, infrastructure drift, a replayed backfill and a false alarm.
- **Paging:** from how fast the error budget burns. A confirmed alert pages at 8 times or more, and opens a ticket from 2 times.
- **Policy checks:** human approval, a cap of 50% on the share of traffic touched, and whether the runbook calls the change reversible.
- **Privacy:** no accounts. The server keeps up to 200 investigations and the audit entries in memory. With a model set, evidence or your question is sent to it with your address as a header.
- **Tests:** they cover the agent, the query engine, the summary checks, the postmortem and the API.
- **Not included:** a real pipeline, pager or infrastructure, and sign in. The previews are text only.
