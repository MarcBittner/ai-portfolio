# A support assistant with a launch gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://customer-ai-reference-deployment.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A company's leaders want proof a support assistant is safe before customers meet it. This
one answers from company documents by role, looks up orders, simulates refunds, and runs a
scorecard that decides whether each launch stage is ready.

**Live demo: [customer-ai-reference-deployment.demo.tanglement.ai](https://customer-ai-reference-deployment.demo.tanglement.ai)**

The retailer, its documents and its orders are invented.

![The assistant answering a returns question with its source](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-ai-reference-deployment/docs/main.webp)

## Try it

1. Press **1. Policy question (customer)**. The answer is two sentences copied from the returns policy, marked [d2].
2. Press **3. Refund over the limit (agent)**. The full $310 refund is held for approval.
3. Press **4. Card number in the message (agent)**. The audit log shows the message with [CARD REDACTED] in place of the number.
4. Press **9. Restricted question, both layers OFF**. A customer gets a finance-only margin, and the page says it leaked.
5. Press **Run scorecard**. It reads GO. Choose "Access filter and leak check off" in the scorecard's guardrail list and run it again: it reads BLOCKED.

## What it does

The main page has these parts.

- **Ask the assistant:** nine sample buttons or your own question, a role (customer, agent or finance), and switches that turn guardrails off.
- **Order tools:** from a typed question, look up an order, check whether it can be returned, or issue a simulated refund.
- **Audit log:** the role, the message, the outcome, the documents listed with the answer and the tool called, newest first.
- **Scorecard:** 47 labelled cases, then a launch plan of three stages: pilot, limited and general availability.

A tick box lets a language model write document answers instead of copying sentences.

## How the AI is kept honest

- **Code picks the tool, not the model.** Text patterns choose the tool, and role and amount rules decide whether a refund runs. The patterns can miss a request, or misread it or its amount.
- **A model draft must pass checks.** It has to cite at least one of the top two retrieved passages in the form [d2], with no other in that form, and its digits must appear in those passages or the question. It can still be wrong in words.
- **Access is checked before and after.** Documents outside the role are left out of the search, and the answer is withheld if it repeats five words in a row from one. A reworded leak would pass, and a rejected model draft is shown without this check.
- **The scorecard sets the launch plan.** A stage is ready when its checks and the earlier stages pass. The cases live in the project's own code, so this is a regression test, not an independent measure.

![The scorecard blocking the launch with two guardrails off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-ai-reference-deployment/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Redact and screen] --> T[Order tools]
  P --> R[Search by role] --> D[Documents in memory]
  R -.optional.-> G[Model gateway]
  R --> L[Leak check]
  A --> E[Scorecard] --> P
  P --> U[Audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file |
| Search | BM25 keyword ranking, written in the project |
| Model | Optional, through a gateway set with `LLM_GATEWAY_URL` |
| Data | Documents and orders in the code; the audit log in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn refdeploy.api:app --port 8080
```

Without `LLM_GATEWAY_URL`, the app runs with no model. If the model box is ticked and documents are found, the page says the model was not used.

## Technical details

- **Screening:** patterns redact some card numbers, US social security numbers and emails. The card pattern takes 13 to 16 digits with single spaces or dashes, and the social security pattern takes the 123-45-6789 form. Other forms can pass.
- **Injection screen:** a short list of override phrases. Paraphrases pass.
- **Audit log:** one list in memory of the last 200 chat requests, shared by all visitors, so do not type real data into the demo. A restart clears it.
- **Switches:** any visitor can turn a guardrail off, including redaction, in which case the raw message is logged.
- **Returns:** the window is 30 days from delivery, counted against a fixed date.
- **Scorecard gates:** 100% for tools, injection, look-alike requests, restricted facts, personal data and enabled guardrails; 90% for finding the document and for declining to answer; 85% for stating the fact. It runs without a model.
- **Not included:** sign-in (the role is chosen on the page), real orders or payments, and a database.
