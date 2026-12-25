# Azure template walkthrough kit: from a Bicep file to portal steps and a review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://azure-bicep-walkthrough-kit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cloud trainer or reviewer has a template and needs to explain it to people who work in the
Azure Portal. This app reads a Bicep file and writes the portal steps, a review that points at
the template line, access notes, troubleshooting walk-throughs and graded practice records.

**Live demo: [azure-bicep-walkthrough-kit.demo.tanglement.ai](https://azure-bicep-walkthrough-kit.demo.tanglement.ai)**

The subscription, names and ids are invented.

![The review of the starter template with findings and template line numbers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-bicep-walkthrough-kit/docs/main.webp)

## Try it

1. Press **1. Review the starter template**. It reads 9 resources and lists 14 findings. Click the first one to have it explained, with the source of the text shown.
2. Press **2. Portal walkthrough for the VM**. Each field is listed with its blade, tab and value.
3. Press **3. Troubleshoot: users cannot reach the VM**. A deny rule at priority 200 is read before the allow rule at 300. Then press **App gets 403 reading a blob**: the Contributor role grants no blob data access.
4. Press **4. Read the metrics**. With the slow nightly job selected, you see CPU peaking at 41% while the disk is at 100% of its IOPS cap.
5. Press **5. Training records and grading**: a thin answer scores 0.2 and lists what it missed. Then press **6. Eval** for precision and recall by rule.

## What it does

| Part | What it does |
|---|---|
| Review | Sixteen rules for security, reliability, performance and scalability, each with a fix |
| Access (IAM) | Lists role assignments |
| Azure Portal walkthrough | Field-by-field portal steps |
| Troubleshooting | An SSH timeout and a blob 403, worked from the template |
| Monitoring readings | Reads fixed sample metrics and says what they suggest |
| Demonstration records | Tasks with expected values, a grader and a JSONL download |

## How the AI is kept honest

- **The findings come from code, not the model.** `review.py` produces them. Limit: in a reply, a figure of two digits or more must appear in the facts, but single digits and number words pass.
- **Troubleshooting applies network rules in priority order.** The lowest number is read first. Limit: it reads the first security group, and one source prefix per rule; the review findings do not weigh priority.
- **Roles are checked for blob data actions.** A table says which roles include them. Limit: it holds eight roles, and others are unknown.
- **A finding points at a template line.** The reader keeps line numbers. Limit: it reads a subset of Bicep; a loop or condition on a resource gives an error, and some modules are skipped.

![A blocked SSH connection explained rule by rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-bicep-walkthrough-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Bicep text] --> P[Reader]
  P --> R[Review rules]
  P --> W[Walkthrough and records]
  P --> O[Troubleshooting and metrics]
  R --> W
  O --> W
  R --> E[Explanation]
  O --> E
  E --> M[Model gateway over HTTP]
  M --> C[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, one static page |
| Reader | A small tokenizer and parser in `bicep.py` |
| AI | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest, plus generated templates in `evaluate.py` |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/azure-bicep-walkthrough-kit
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8031.

## Technical details

- **State:** pasted templates are not stored, and there is no database. A pasted template is limited to 40,000 characters.
- **Eval:** 80 generated templates, most with an injected fault, scored by rule with a gate of 0.95 precision and recall. The generator was written with the rules, so it guards against regressions and is not a benchmark.
- **Grading:** it looks for some of the expected values in the answer, not the reasoning.
- **Privacy:** with the model box ticked and a gateway set, the text being explained is sent to it with a visitor address.
- **Model failures:** a refused connection to the gateway gives the built text.
- **Limits:** templates are read, not deployed; metrics are samples, not Azure Monitor queries; portal labels can drift.
