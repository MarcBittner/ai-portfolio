# Security baseline agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fintech-security-baseline-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A company that holds customers' money has to show its bank partners that its security works.
This app reads a sample estate, lists the gaps with the evidence for each one, ranks
the fixes, and answers a partner's questions from what it found.

**Live demo: [fintech-security-baseline-agent.demo.tanglement.ai](https://fintech-security-baseline-agent.demo.tanglement.ai)**

The company, its cloud setup, people and laptops are invented.

![A finished baseline run with its trace and control roll-up](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fintech-security-baseline-agent/docs/main.webp)

## Try it

1. On **Baseline**, press **Run baseline**. The trace shows the plan, each tool call, the findings and the evidence checks.
2. Open **Findings** and click the DATA-01 row. It shows a public bucket of identity documents, with the two Terraform lines. **Considered and cleared** lists three look-alikes with the reason for each.
3. Open **Work queue**. Fixes are ordered by risk removed against friction added, and key rotation is deferred.
4. Open **Ask** and press `How quickly is access removed after someone leaves?`. The answer cites controls. Then press `What is our FedRAMP authorization status?`, which gets no answer.
5. Open **Guard**. Press **Read the sponsor-bank ledger account** and **Apply a fix**: both are blocked and logged. **Run with a 5-call budget** stops after five calls.

## Screens

| Screen | What it does |
|---|---|
| Baseline | Runs the agent, shows the trace, the estate inventory, a control roll-up and a kill switch |
| Findings | Severity, evidence, a proposed fix, and the look-alikes that were cleared |
| Work queue | Fixes ranked by score, with a decision: this sprint, next sprint or defer |
| Ask | Questions about the controls, with sample questions and optional model phrasing |
| Guard | Buttons that try a blocked account, a write action and a small budget |
| Eval | Results against a hand-typed list of planted gaps, next to a keyword scan |

## How the AI is kept honest

- **Severity is set by code.** The check code sets it, and no model is asked for it. The limit: an optional model explanation is shown under a finding and is not checked against the evidence.
- **The answer on Ask is written by code.** Optional model phrasing appears under it, and is dropped if it adds new digits, cites no id, or cites an id it was not given. An id here is capitals, digits, dots and hyphens in brackets. The limit: numbers written as words and the claims themselves are not checked.
- **Each finding carries its evidence.** It is a cited line, a cited record, or a search that found no matching record. A second lookup must give the same result for the finding to read "evidence verified". The limit: it reads the same loaded copy, so it does not show that the check cited the right place or that its rule is right.
- **The checks ask for data through one gate.** It refuses writes, unknown tools, other accounts, calls past the budget or after the kill switch, and logs attempts. The limit: it runs in the same program. Quoting and the inventory read the sample data directly.

![A finding with the Terraform lines behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fintech-security-baseline-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Run: 12 checks]
  R --> G[Guard] --> T[Read-only tools]
  T --> S[(Terraform files and generated records)]
  A --> Q[Ask: word matching over controls]
  A -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with its own script, no build step |
| Data | Terraform files in `src/baseline/sandbox/` and records built by `seed.py`, no database |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/fintech-security-baseline-agent
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m baseline.evaluate
uvicorn baseline.api:app
```

Then open http://localhost:8000.

## Technical details

- **Privacy:** no sign-in. When a model is configured, it receives the finding title, control id and up to 120 characters of evidence, or your question and one control's status. With a question or an explanation goes a visitor id, taken from the forwarding header or the connection address. Opening **Eval** also sends one finding, with an empty id.
- **Stopped runs:** after a stopped run, a control that has an evidence source and no finding reads "passing" even if its check did not run. Read the roll-up after a complete run.
- **Ask:** it matches words and answers with up to two controls that share enough of them, whatever you meant. The server rejects a question under 3 characters.
- **Work queue:** risk weights are 5, 4, 3 and 2 from critical to low. A fix is deferred when friction exceeds the weight by 2 or more.
- **Evidence:** Terraform is read by a small line-based reader that handles the subset used here. The cloud access key planted in a workflow file is masked in the evidence.
- **Not included:** live cloud connectors and applying fixes. Two controls read "not assessed", and control wording is paraphrased.
