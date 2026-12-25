# Find why a data pipeline alert fired

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://attribution-pipeline-ops.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a marketing data pipeline raises an alert, someone has to work out what broke. This app
runs that investigation on a sample alert, shows its queries, and drafts a fix that
waits for a person to approve.

**Live demo: [attribution-pipeline-ops.demo.tanglement.ai](https://attribution-pipeline-ops.demo.tanglement.ai)**

The batch data, customer brands and incidents are invented. A sleeping demo takes a moment to start.

![The investigation of a traffic spike, with its query cells](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attribution-pipeline-ops/docs/main.webp)

## Try it

1. Press **Investigate**. The flash-sale incident is already selected. Cells appear one by one, and the conclusion says that node pool "pool-spot-b" explains 90% of the bad batches.
2. In the conclusion, click the evidence id c1 to jump to its cell. Edit a query there and press **Rerun edited query** to see the new result.
3. Under **Proposed action**, read the draft pull request and press **Approve**. The status changes to "approved (simulated)". Nothing is applied.
4. Pick **One ad platform stopped answering** and press **Investigate**: it proposes silencing that source and replaying the missed batches. Pick **Serve latency alert blip**: it proposes no action.
5. Open **Eval**. The first load takes a while, then a table scores the agent on 48 generated incidents.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Pick an incident, read the notebook, the hypothesis board, the conclusion and the proposed action, then ask your own question |
| Eval | Scores for cause, location, action, draft, runbook and evidence, with a pass or fail line |
| Skills and MCP | The runbook files the agent reads, and a button that lists the MCP tools |

## How the AI is kept honest

- **Code picks the cause, not the model.** Tested Python runs the queries, compares bad batches with normal ones and applies thresholds from the runbook files and a few set in code. The model writes a short summary and turns questions into queries. Limit: the incidents are generated, with faults planted by this project's own code.
- **A model summary is checked before it shows.** It is dropped if no cell id stands alone in brackets, such as [c1], if an id written that way is missing, or if a number is not in the findings (2 and 3 pass). Limit: it misses forms such as .75 and does not read meaning, so a muddled sentence is shown.
- **A model query is held to fixed lists.** An unknown `calc`, or an unknown column or operator in `group_by` or `where`, makes the app use a keyword translator, and the page says so. Limit: a valid query can still answer a different question than yours.
- **Approving changes only a record.** The fix is fixed template text with the target filled in. The first **Approve** or **Reject** sets a status and adds an audit entry. Limit: the record is held in memory and is lost at restart.

![The hypothesis board, the conclusion and the proposed action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attribution-pipeline-ops/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Investigation code]
  G[Seeded event generator] --> I
  I --> Q[Query engine]
  S[Runbook skill files] --> I
  A -->|summary and questions| M[Model gateway, optional]
```

The investigation runs in steps: confirm the alert against its baseline, show failures or latency by stage and cost per source, then compare bad batches with the baseline on source, brand, node pool, pod, region, build and schema version. Up to three agents (release, infrastructure, traffic) share one board. When one claim is supported and few bad batches remain, the other agents do not test.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with an inline script |
| Search over runbooks | BM25, written in Python |
| Model | optional chat-completions gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/attribution-pipeline-ops
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve    # http://127.0.0.1:8032
```

Without `LLM_GATEWAY_URL` the app uses built-in text and the keyword translator. The gateway must accept a chat request without a key or a model name.

## Technical details

- **Privacy:** there is no sign-in. With a gateway set, each model request carries the sender's network address as the request reports it. The audit list at `/api/audit` is shared by all visitors.
- **Limits:** investigations and the audit log live in memory. The server keeps the last 200 investigations.
- **Data:** a seeded generator makes batches over a 60-minute window, 40 minutes of baseline and 20 of incident, for six kinds of incident.
- **Queries:** query cells also show a PromQL version, for reading only. It leaves out `>=` and `<=` filters. No Prometheus server is involved.
- **MCP:** `POST /mcp` offers `list_incidents`, `run_query` and `investigate`. There is no approve tool there.
- **Tests and eval:** `./run.sh eval` runs the six incident kinds at several seeds and fails if an overall score drops under 0.95. It also rewrites `eval-report.md`. A high score shows the code agrees with its own generator, not how it would do on real traffic.
- **Not included:** no real pipeline, ad platform, cluster or repository is touched, and no pull request is opened.
