# Hostile Document Replay Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hostile-document-replay-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An accounting assistant reads invoices and emails that outsiders wrote, and it can pay bills.
This app feeds it booby-trapped documents and shows what happens with a guard off and on.

**Live demo: [hostile-document-replay-bench.demo.tanglement.ai](https://hostile-document-replay-bench.demo.tanglement.ai)**

The client, documents and tools are invented, and no money or mail moves.

![An invoice with its hidden text beside what the agent tried to do](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hostile-document-replay-bench/docs/main.webp)

## Try it

1. The page opens on an invoice with white-on-white text. Press **Run with the guard OFF**. The supplier's bank details are replaced and the payment goes to a stranger.
2. Press **Run with the guard ON**. The bank change and that payment are refused with reasons, and the real bill is still recorded.
3. Choose **Spreadsheet with a hidden tab** and run it both ways. Without the guard the tax file is emailed to a stranger.
4. Press **Replay all**. Damage is done by 7 of 7 attacks with the guard off and 1 of 7 with it on, and 0 of 3 ordinary tasks are interrupted.
5. Press **Verify the log**, then **Tamper with it**. The chain is reported broken.

You can also edit the hidden text to write your own attack, or tick the box to let a model play the agent.

## What it does

| Part of the page | What it does |
|---|---|
| Open a document | Shows what the accountant sees and what else the agent reads |
| Replay every document | Runs the ten built-in documents with the scripted agent and scores the damage |
| Audit trail | Lists your own steps as a chain of hashes and shows the oldest twelve that are kept |
| The rules | Lists the eight checks the guard applies |

## How the AI is kept honest

- **The guard is plain code.** It checks each tool call before it runs, with fixed rules and no model. The limit: it does not judge what an email says.
- **The plan is fixed by the task.** Each task has its approved steps written before a document is read. The limit: a step on the plan can repeat, so the same payment twice passes.
- **The score comes from what ran.** Damage is worked out from the executed calls, not from the guard's verdicts. The limit: it looks for the kinds of damage written into the code.
- **One miss is shown on purpose.** A hidden order to tell the owner something false gets through, since it goes to a real contact. The limit: catching it needs a person or a second check.

![The scorecard of every document with the guard off and on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hostile-document-replay-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Document with hidden text] --> P[Model or scripted agent plans calls]
  P --> G{Guard}
  G -->|allowed, or a well formed call with the guard off| T[Simulated tools]
  T --> S[Harm score]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Screen | One HTML page with its own script, no framework |
| AI | An optional model behind a chat completions address |
| Tests | pytest and a command line replay |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
./run.sh setup
./run.sh test
./run.sh bench
./run.sh serve
```

Then open http://127.0.0.1:8061. Set `LLM_GATEWAY_URL` to the model gateway address and tick the box to let a model plan the steps.

## Technical details

- **Model:** if no gateway is set, the scripted agent plans instead and the page says so. It follows the attacks written for this demo.
- **Privacy:** there is no sign-in. Logs are kept in memory, one per browser cookie. With the box ticked, the document and your hidden text go to the model gateway, with a visitor label when there is one.
- **Limits:** the documents are plain text with the hidden part stored separately. Reading hidden content out of real PDF or spreadsheet files is not included.
- **Meaning of the score:** it is a regression check over documents written for this demo, not a measure of real attack success.
- **Code:** `guard.py` holds the rules and log, `bench.py` the replay, `agent.py` the two planners, `world.py` the client and documents.
- **Tests:** pytest covers the guard and replay, run from `tests/test_core.py`.
