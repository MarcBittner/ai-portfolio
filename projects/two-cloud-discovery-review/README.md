# Document review that survives a failing model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-cloud-discovery-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

In a lawsuit, someone must sort many documents into the important, the private and the irrelevant. This app has a model do the first pass, checks its answers, carries on when a model fails or the run stops, and sends doubtful ones to a person.

**Live demo: [two-cloud-discovery-review.demo.tanglement.ai](https://two-cloud-discovery-review.demo.tanglement.ai)**

All the data is invented.

![The batch after a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-cloud-discovery-review/docs/main.webp)

## Try it

1. With provider health on flaky, press **1. Run the batch**. 46 documents are handled: 44 get a label and 2 empty scans become dead letters. Counters show retries, failovers and rejected outputs. Click a row to read its trace.
2. Press **Reset**, then **2. Crash after 20**, then **3. Resume**. The run skips the 20 finished documents and ends with the same labels as an unbroken run.
3. Press **4. Run again (idempotent)**. Nothing new is processed and the count of provider calls does not move.
4. Press **Reset**, pick outage and press **1. Run the batch**. The first model is down, so documents fail over and the latency figures rise.
5. Press **6. Live model, 5 docs**, then **7. Eval**. A real small model is asked about five documents. The eval table compares guardrails on and off.

## What it does

- **Run the batch**: labels each document hot, privileged, responsive or not responsive, with a trace for each.
- **Crash after 20** and **Resume**: show that committed work is kept.
- **Retry dead letters**: tries the failed documents again.
- **Live model**: sends five short documents to a real model; a server error or a rejected reply falls back to the simulated second model, then rules. A used-up gateway allowance stops the run with an error.
- **Eval**: scores the labels against the known answers for three provider health levels.

## How the AI is kept honest

These apply with the guardrails box ticked, as it is when the page opens.

- **A reply is checked before it is used.** It must be readable JSON with a known label, and a positive label must come with a quote found in the document. Limit: a not responsive reply needs no quote.
- **Positive model labels get a second opinion.** The second model is asked too; if the two differ, the more serious label is kept. A short document then goes to review. Limit: if the second model times out, the first answer stands, and a long document can still be accepted on another part.
- **A failed model has a fallback.** The first model is tried twice, then the second model twice, then keyword rules, and a label chosen from the rules goes to review. Limit: the rules are a few words and miss other phrasing.
- **Finished work is remembered.** Each document is keyed by its id, its text and the prompt version, so a resumed or repeated run skips it. Limit: the memory is lost when the server restarts.

![The reviewed batch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-cloud-discovery-review/docs/after.webp)

The first and second models stand in for Amazon Bedrock and Azure OpenAI. Both are simulated, with faults injected from a fixed seed. No call goes to either cloud.

## Architecture

```mermaid
flowchart LR
  Doc[Document] --> Split[Split into chunks]
  Split --> A[First model]
  A --> Check[Reply check]
  Check -->|rejected or timeout| B[Second model]
  B --> Check
  B -->|rejected or timeout| Rules[Keyword rules]
  Check --> Second[Second opinion]
  Second --> Store[Label or review]
  Rules --> Store
  Split -->|empty| Dead[Dead letter]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Input shapes | Pydantic |
| Page | One HTML file with its own script |
| Live model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Storage | process memory only |

## Run it

You need Python 3.11 or later. Without a gateway address the live button returns an error and the rest works.

```bash
pip install -e '.[dev]'
python -m batch_review.evaluate
uvicorn batch_review.api:app --port 8080
```

## Technical details

**Privacy.** The documents are built into the app. With a gateway set, the live button sends five of them to it.

**Limits.** Latency and cost units of the simulated models are fixed figures, not measurements. The demo job is shared, so two visitors at once see each other's progress. Long documents are split only at blank lines, aiming at 600 characters, so one long paragraph stays whole. The most serious label found wins. Dead letters are not retried by a plain run.

**Data.** The documents come from a generator with a fixed seed, for a made-up dispute about a supply contract.

**Eval gate.** It reads the flaky level with guardrails on: accuracy at least 0.88, hot document recall at least 0.95 and no positive label accepted with a quote that is missing from its document. The other levels are shown and not gated.

**Tests.** Run `pytest -q`.

**Not included.** No real cloud account, no upload of your own documents, no sign-in.
