# Compliance proof-of-concept assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://compliance-poc.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A company that sells compliance automation has to show each prospect what can be checked by
software and what stays manual. This app takes a prospect's systems and discovery notes, works
that out per framework, drafts the read-only access request, and tests the design against
recorded sample responses.

**Live demo: [compliance-poc.demo.tanglement.ai](https://compliance-poc.demo.tanglement.ai)**

The three prospects, their records and their logs are invented.

![Coverage and design for a sample prospect](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/compliance-integration-poc-assistant/docs/main.webp)

## Try it

1. Press **1. Meridian: a clean evaluation**. You see steps with owners, risks with their sources, coverage per framework and a READY design.
2. Press **2. Tallgrass: what can not be automated**. The design is ready, but coverage is low and manual controls say what to connect, or ask for evidence by hand.
3. Press **3. Harborview: the evaluation is blocked**. The design is marked BLOCKED, and the diagnosis names an organization policy that denies a cloud read.
4. In the third panel, choose github in the list and press **Diagnose**. The cause is a token that single sign-on has not authorized.
5. Press **4. Show the eval** for the results per cause, the known misses and the gate result.

## What it does

| Part | What it does |
|---|---|
| Prospect | Picks one of three sample prospects and shows its systems and notes |
| Analyze | Lists steps, risks and coverage for SOC 2, ISO 27001 or HIPAA |
| Generate | Lists the permissions per connector, writes the access request and validates the design |
| Diagnose | Reads a connector call log, recorded or pasted, and names a cause and a fix |
| Run eval | Scores the rules on labelled logs and design cases |

## How the AI is kept honest

The model is optional. It is used when you tick the box and a gateway is configured, and not for a log read as healthy or inconclusive.

- **Rules decide, the model words.** Coverage, readiness and the cause come from code. The model can reword the summary, the access request and the diagnosis, so its sentences can still be wrong.
- **A reworded access request is checked for its permissions.** It is kept if it contains each requested permission, no other permission spelled as in the app's catalog, and the words read-only. A permission the catalog does not list would pass.
- **A reworded summary or diagnosis gets a narrow check.** The summary must contain a coverage number and no digits the model was not given. The diagnosis must repeat one of a few kinds of token from the evidence, such as a status code. A rejected text is replaced by the rule-written one.
- **A check that could not run is left out of validated coverage.** Analyze shows what connected systems could support, while Generate leaves out checks that did not run. The design is BLOCKED when a permission is unapproved or fails the read-only rule, or a check cannot read its sample. The blocked draft is still shown.

![The page after working through the steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/compliance-integration-poc-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Sample prospects and logs] --> A
  A --> P[Plan and coverage rules]
  A --> V[Design validator]
  A --> G[Log diagnosis rules]
  A -->|optional wording| M[Model gateway]
  M --> K[Text checks] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, served by Uvicorn |
| Page | One plain HTML file with its own script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | Sample prospects held in code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model or key is needed.

```bash
cd projects/compliance-integration-poc-assistant
./run.sh setup
./run.sh demo
./run.sh test
./run.sh eval
./run.sh serve
```

The last command serves the app on this machine, on port 8022 by default.

## Technical details

- **Catalog:** 7 connectors and 11 automated checks, each with its permissions and the controls it supports.
- **Read-only rule:** a permission name is split into words, and a write word in lower case or capitalized, such as Put or delete, or a wildcard, rejects it. A write in all capitals, or named another way such as add, would pass.
- **Diagnosis:** pattern matching over log lines. A log with no known pattern reads as inconclusive, except that one with a 200 OK and no standalone 4xx or 5xx number reads as healthy.
- **Eval:** 27 labelled logs, two of which the rules miss, and 10 design cases. The cases were written with the rules, so this guards against regressions and is not a benchmark.
- **Model failures:** with no usable reply the rule-written text is generally shown. A rate limit can leave the summary empty, and some malformed replies make the request fail.
- **Privacy:** when the model is asked, text about the prospect, the permission list or log evidence is sent to the gateway, with the first forwarded or connecting address as a visitor id.
- **Limits:** sample responses stand in for live provider calls, and the control mappings are simplified. This is not an audit opinion.
