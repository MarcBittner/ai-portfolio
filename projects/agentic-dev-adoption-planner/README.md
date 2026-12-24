# From discovery notes to a rollout plan for coding agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agentic-dev-adoption-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that buys coding agents still has to decide how to run them safely and why people
stop using them. This app reads notes about a customer and proposes a setup, checks it,
finds the cause of failing calls and watches weekly use.

**Live demo: [agentic-dev-adoption-planner.demo.tanglement.ai](https://agentic-dev-adoption-planner.demo.tanglement.ai)**

All customers, notes and logs are invented.

![A recommended setup with the sentences behind each reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agentic-dev-adoption-planner/docs/main.webp)

## Try it

1. Press **1. Larch Bank: a clean rollout**. It recommends a centralized harness, quotes the notes behind it, and marks the Terraform ready.
2. Press **2. Tern Logistics: the pilot is failing**. The Terraform is blocked because 10 of 24 recorded agent sessions would run. The diagnosis names an untrusted certificate and quotes the log lines.
3. Press **3. Quill Games: adoption stalled**. Eight weeks of figures point to an approval bottleneck.
4. Press **4. Patterns across customers** for steps that apply to two or more of them.
5. Press **5. Show the eval** to see the scores and the sentences the rules miss.

## What it does

| Part | What it does |
|---|---|
| Analyze | Setup, rollout waves, onboarding tasks, risks and product feedback |
| Generate | A Terraform module call and the checks run against it |
| Diagnose | Matches log lines to known failures, with a note where one fits |
| Show adoption | Weekly sessions, gateway share and approval wait, with a cause if one is found |
| Show patterns | Steps for recurring facts that have a playbook |
| Run eval | Scores for the rules on labelled cases |

## How the AI is kept honest

- **The rules decide and a model only words the result.** Setup, cause and ready status come from code. Model text is used for the recommendation and the diagnosis, on request. Limit: its wording passes a loose keyword check, so a wrong sentence with the right word gets through.
- **Ready means the checks passed.** The checks read the generated Terraform text and replay the recorded sessions. Limit: the module it calls is not part of this project, and nothing is applied.
- **A log with no known phrase is not diagnosed.** Log lines that match none of the known phrases are called inconclusive. Limit: a known phrase can set the cause even when the line is about something else.
- **A fact keeps its sentence.** Each fact read from the notes carries the note and the sentence. Limit: facts are found with patterns, and other wording is missed.

![A blocked setup with the diagnosis and its log lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agentic-dev-adoption-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  N[Discovery notes] --> F[Facts]
  F --> P[Setup and plan]
  F --> T[Module call text]
  T --> C[Checks and session replay]
  L[Log lines] --> D[Diagnosis]
  W[Weekly figures] --> A[Adoption call]
  P -.->|on request| M[Model wording]
  D -.-> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic |
| Rules | Python with regular expressions |
| Output | Module call text for AWS or Azure |
| Model | Optional, behind `LLM_GATEWAY_URL` |
| Page | One static HTML file |
| Tests | pytest, plus an eval that can fail the check |

## Run it

Needs Python 3.11 or newer. The app is at http://127.0.0.1:8023.

```bash
cd projects/agentic-dev-adoption-planner
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Facts read:** cloud, air gap, inspected traffic, keys in environments, missing audit trail, compliance needs, identity provider and others.
- **Setup rule:** notes that match the patterns for an air gap, keys in environments, a missing audit trail or a compliance need give the centralized harness. Otherwise it is a pilot in the workspaces. The patterns miss other wording and ignore negation.
- **Diagnosis:** certificate trust, name lookup, role access, memory and approval queue. A pasted log may be up to 8,000 characters.
- **Eval:** the cases were written together with the rules, so it guards against regressions and is not a benchmark.
- **State:** the three customers are built in. There is no database.
- **Not included:** applying Terraform, live telemetry and sign-in.
