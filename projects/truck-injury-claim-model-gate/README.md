# A release gate for a claim-note reader

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://truck-injury-claim-model-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An insurer reads truck crash injury claims early to spot a lawyer, surgery or opioids, because these drive the cost. This app shows how a change to the reading model is checked on labelled sample notes before a second person signs it off.

**Live demo: [truck-injury-claim-model-gate.demo.tanglement.ai](https://truck-injury-claim-model-gate.demo.tanglement.ai)**

All the data is invented.

![The release gate page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/truck-injury-claim-model-gate/docs/main.webp)

## Try it

1. **Drug list cleanup** is already selected. Press **Run pipeline**. The evaluation fails: some opioid mentions are now missed, while body part, surgery and attorney are unchanged.
2. Press **Investigate**. A table shows which tools were read, whether the model or a fixed rule chose each one, and a short summary.
3. Choose **Quick fix for AccessDenied** and run it: the plan grants "bedrock:*" on everything and opens SSH to the internet. **Longer extraction prompt** passes two gates and is rolled back at 25% of traffic.
4. Choose **Wider surgery phrasing** and run it. Press **Approve** with the name dana, the author: refused. Type lee and press it again: promoted. Both attempts appear in the record.
5. Press **Read note** to see the model and the fixed rules read one note side by side.

## What it does

- **Pick a change**: four prepared releases, each with a one-line description of what changed.
- **Run pipeline**: a scan of the Terraform plan, then a field-by-field score on 40 labelled notes, then a canary. The first failure stops the line.
- **Investigate**: an agent reads the results through four read-only tools.
- **Approve**: a second typed name promotes a release that passed.
- **Read note**: a live reading compared with the rules.

## Why it is built this way

- **Code decides each gate.** The model picks what to read and writes a summary; its tools only read. Limit: the approve request itself is open to whoever can reach the page.
- **Fields are scored one by one.** Accuracy may drop at most 2 points per field, and each flag needs at least 95% recall. Here the shortened drug list leaves opioid recall at 47.8%. Limit: the notes are short generated sentences.
- **Model output is checked before use.** A tool choice that names no unread tool is replaced by a fixed order. The summary is cut at its last full stop, and if a run of digits in it is nowhere in the evidence, rules write it instead. Limit: only digit runs are compared, so a wrong figure built from them, or a number in words, passes.
- **The author cannot approve their own change.** The server compares the typed name with the author, ignoring capitals and outer spaces. Limit: names are not signed in, so the author can type another one.

![A blocked release with its scores](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/truck-injury-claim-model-gate/docs/after.webp)

The IAM scan flags an allowed action ending in a star, a resource of exactly a star, and a security group rule of type ingress that lists 0.0.0.0/0. Other wide grants, such as an inline ingress block, a resource ending in a star or an IPv6 opening, pass it.

## Architecture

```mermaid
flowchart LR
  Release[Prepared release] --> Scan[Plan scan]
  Scan --> Eval[Field scores]
  Eval --> Canary[Canary steps]
  Canary --> Approve[Second name]
  Approve --> Record[Hash-chained record]
  Agent[Investigator agent] --> Tools[Read-only tools]
  Tools --> Scan
  Tools --> Eval
  Tools --> Canary
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Tool protocol | MCP over HTTP, JSON-RPC 2.0 |
| Infrastructure file | Terraform policy for Bedrock invoke in `bedrock.tf` |
| Pipeline file | `.gitlab-ci.yml` |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or later. Without a gateway address the agent follows the fixed order and the note reading shows no model answer.

```bash
pip install -e '.[dev]'
pytest -q
python -m claimpipe.cli eval --release opioid-regression
uvicorn claimpipe.api:app --port 8080
```

The third command exits with 1 on purpose: that release fails the gate.

## Technical details

**Privacy.** With a gateway set, the note you type is sent to it, and so are the release facts. Use invented text.

**Limits.** The extractor versions under release are fixed rules, so the scores say nothing about how good a language model is. Canary error rates and latencies are written into the releases file, not measured from traffic. Nothing is deployed when a release is promoted. The record keeps the latest 200 recorded approval attempts in memory, and the page shows the last 8.

**Data.** The 40 notes and their labels are generated in `notes.py`.

**Tests.** `pytest -q` covers the gates, the record, the command line, the tool server and the reply checks.

**Not included.** No call to a cloud account. The demo does not apply the Terraform file or run the pipeline file.
