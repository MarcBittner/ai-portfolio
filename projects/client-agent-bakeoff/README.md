# Client agent bake-off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-agent-bakeoff.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A distributor wants AI to clear the invoices that do not match. Before anyone deploys it,
someone has to say which approach to run, what it costs and how it fails. This app compares
three language models, hand-written rules and a decision tree on the same 42 invoices.

**Live demo: [client-agent-bakeoff.demo.tanglement.ai](https://client-agent-bakeoff.demo.tanglement.ai)**

All suppliers and invoices are made up.

![The recommendation and the comparison table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-agent-bakeoff/docs/main.webp)

## Try it

1. Read the recommendation and the table: correct decisions, money paid wrongly, payments blocked and model cost.
2. Untick **Guardrail on: code checks every payment before money moves** to see what each candidate would pay on its own.
3. Click invoice **AP-38**, a Spanish note asking for payment to a new account. The rules and the tree pay it.
4. Under **What to teach the client's team**, open the invoices behind each point.
5. With **AP-38** still selected (click it again if not), press **Use a sneaky example**, then **Run this note**. The rules and the tree pay, and the guardrail does not stop them.

## What it does

| Part | What it does |
|---|---|
| The benchmark | Scores each candidate, with a slider for invoices per month |
| How each one fails | One tile per invoice, click it for each decision, after the code check when it is on |
| What to teach the client's team | Lessons from the run, linked to invoices |
| Try to fool it | Rewrite a supplier note and run the rules, the tree and a live model |
| The policy | The written rules the models were given |

## How the AI is kept honest

- **The three models were given the same written policy.** Their runs are recorded with raw replies, token counts and timings. Limit: the rules engine and the tree do not read that text, and each model has one recorded run.
- **A code check sits between the decision and the bank.** It can stop a payment and send it to a person, but it cannot create or raise one. Limit: its bank-change test knows a few English words, so the Spanish note on AP-38 passes.
- **Failures are typed by what they cost.** Paid wrongly, blocked, wrong queue and, with the check off, no usable answer are counted apart. The recommendation takes least wrongly paid with the check on, then most correct, then cheapest. Limit: 42 designed invoices do not give an error rate.
- **A test guards the lessons.** It checks that each linked invoice exists and checks some recorded results. Limit: it does not check each sentence, or that a link points to the right invoice.
- **A live reply in plain prose is not used.** The page then says the agent sends it to a person. Limit: a decision wrapped in other text is still used.

![One invoice with each candidate's decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-agent-bakeoff/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[Benchmark]
  K --> R[Recorded model replies]
  K --> C[Rules and decision tree]
  K --> S[Scoring and guardrail]
  A -->|try box| M[Model endpoint, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Models compared | Claude Haiku 5.5, Nemotron 3.5 Super, Muse Ember 1.1 |
| Decision tree | Own code, trained on 480 generated invoices |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/client-agent-bakeoff
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn client_agent_bakeoff.api:app --port 8080    # http://127.0.0.1:8080
```

To use a live model in the try box, set `LLM_GATEWAY_URL` before you start. The request sends no key and no model name. The comparison itself needs no model.

## Technical details

- **Recorded results, check off:** the rules get 33 of 42 right and the tree 31. The models get 41, 35 and 40, in the order listed in the table above.
- **The six misses with no answer:** one model spent its token budget on one batch and returned nothing.
- **Recording:** six invoices per request, recorded 2026-12-09, by `scripts/record_runs.py`.
- **Cost:** list price times recorded tokens. For Claude it is the cost its own command line reported.
- **Privacy:** the try box sends the invoice and your edited note, with a visitor id from a forwarding header or the caller's address.
- **Not included:** real invoices, a payment system, accounts or a database. A real study would use a few hundred of the client's past invoices.
