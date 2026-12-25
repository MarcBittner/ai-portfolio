# Which data pipeline is late, broken or too costly

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://event-pipeline-contract-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A data platform team gets asked three things about a pipeline, the chain that moves events from an
app into reports: is it behind, did the data change shape, and why does it cost so much. This
console checks five pipelines, proposes a fix where one is needed, and lets a person approve it.

**Live demo: [event-pipeline-contract-console.demo.tanglement.ai](https://event-pipeline-contract-console.demo.tanglement.ai)**

The pipelines, events and costs are invented.

![Five pipelines with status, delay, contract breaks and cost, and the broken one selected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-pipeline-contract-console/docs/main.webp)

## Try it

1. The page opens on Membership events: a producer renamed a money field. Two of five sample events break the contract, and a table shows who reads that field.
2. Press **Ask the model**. A note for the owning team appears, and the line under it says who wrote it.
3. Press **Approve**. The page shows the decision and says nothing real changed.
4. Click Chat messages to search, then Live video viewership. Both are behind, but the first gets more consumers and the second needs more partitions first.
5. Under **Data contract**, edit a sample event and press **Check events**.

## What it does

| Part | What it does |
|---|---|
| Pipeline list | Status, delay, contract breaks, cost a day and who hears about it |
| Proposed fix | The note, the fix, and the buttons to ask, approve or reject |
| Lag | Events waiting, arrival and handling rates, consumers and partitions |
| Cost | Cost against the usual, per million events, and small files |
| Data contract | The agreed fields, the breaks with the readers of each broken field, and a box to check your own events |
| Eval | Five cases labelled by hand, compared with what the code decides |

## How the AI is kept honest

- **Code decides status, paging and the allowed fixes.** The model is not asked for them. Limit: the thresholds are fixed numbers, such as a cost of 1.4 times the usual.
- **A model draft is checked before it is shown.** It is refused if no JSON object with a note can be read from it, it picks a fix the checks do not allow, or its note has digits that are not in the facts. Limit: commas are dropped before digits are compared, numbers written as words pass, the meaning is not checked, and a reply with no text in it can end in a server error.
- **Without a model the note comes from code, and the page says so.** This covers no address set, an unreachable server and an offline answer. Limit: the note is a fixed template chosen by the main status, and a bare host name as the address ends in a server error.
- **A decision is only recorded.** The server refuses a fix that the checks do not allow for that pipeline. Limit: there is no sign in, and the log is shared, short and lost on restart.
- **The contract check is plain rules.** A missing field, a wrong type or a value outside the agreed list is a break. A new field is allowed. Limit: it has no range checks, so a negative amount passes.

![A contract break with the field, the problem and the readers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-pipeline-contract-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  D[Pipeline data in code] --> E[Rules: contract, lag, cost]
  A --> E
  E -->|facts| M[Language model, optional]
  M --> C[Draft checks]
  C --> A
  A --> L[Decision log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | one static HTML file with an inline script |
| AI | a chat completions server at the base address in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pipeconsole.api:app --app-dir src --port 8080
```

To use a model, set `LLM_GATEWAY_URL` before the last command. The request carries no key and no model name.

## Technical details

- **Lag rule:** consumers beyond the partition count do not raise the handled rate. More partitions are proposed when a pipeline is past its delay target and the consumers needed, with a quarter of spare room, outnumber the partitions.
- **Cost rule:** a spike is 1.4 times the usual or more. Compaction is proposed when there is a spike and more than 10,000 small files.
- **Paging:** a contract break in a money pipeline's sample events reads page on-call. Other problems read ticket. Checking your own events redraws the contract results, not the list of pipelines. Nothing is sent to anyone.
- **Privacy:** no accounts. When the model is asked, it gets the pipeline's figures and contract results, and the visitor's forwarded address goes along as a header.
- **Decision log:** the last 50 decisions, in memory.
- **Tests:** they cover the eval cases, contract types, three refused drafts, the fallback and the approval check.
- **Not included:** a connection to a real broker or warehouse, and sign in.
