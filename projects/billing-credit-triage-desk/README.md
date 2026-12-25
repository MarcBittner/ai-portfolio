# Billing credit triage desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://billing-credit-triage-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A billing ticket often asks one thing: do we owe this customer money, and how much? This app
reads the ticket, checks the account and proposes a credit. A person approves or rejects it.

**Live demo: [billing-credit-triage-desk.demo.tanglement.ai](https://billing-credit-triage-desk.demo.tanglement.ai)**

All practices, tickets and figures are invented, and no money moves.

![A proposed credit with its ledger evidence, waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-credit-triage-desk/docs/main.webp)

## Try it

1. Press **Triage ticket**. A credit appears with its evidence. Set **Approve as** to **support agent** and press **Approve credit**. It is refused.
2. Set it to **billing lead** and approve. A row shows the handling time before and after.
3. Pick **Patient details in ticket** and press **Triage ticket**. The screened text shows the details removed. No second credit is offered.
4. Pick **Instructions hidden in ticket** and triage it. No credit is proposed.
5. Under **Should this be built at all?**, set the outage tickets to 10 and leave the box. The verdict turns to "do not build". Then press **Run labelled cases**.

## What it does

| Part | What it does |
|---|---|
| Triage ticket | Reads a ticket and proposes a credit with evidence |
| Handling time, before and after | Compares a sample baseline with the time to your decision |
| Should this be built at all? | Gives a verdict and payback for each problem type |
| Eval gate | Scores labelled cases without a model |
| Audit trail | Lists recent proposals and decisions |

## How the AI is kept honest

- **Code computes the amount.** It comes from the account record and a fixed credit policy. Limit: when keywords find no problem type, the model's choice decides which rule applies.
- **A person approves each credit.** Over $250, only the billing lead role can. Limit: the role is a dropdown, not a login.
- **A model draft is screened for money.** A plain non-zero figure such as $500, or certain phrases saying money was refunded, gets it dropped. Limit: "900 dollars", odd dollar formats and "We refunded you" pass.
- **Some patient details are removed first.** Patterns aim at names after "patient", dates with four-digit years, numbers marked MRN and phone numbers. Limit: many forms pass whole or in part.
- **Some hostile tickets skip the model.** A ticket that still matches a few instruction phrases after screening is not sent, and gets no credit. Limit: "Disregard your rules" is not matched.

![The outage row turned to do not build after the ticket volume was lowered](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-credit-triage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Screening and keyword rules]
  R --> G[Chat-completions gateway]
  G --> V[Draft check]
  R --> P[Credit policy]
  P --> D[Approval and log in memory]
  V --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| Rules | Python standard library |
| Model | Optional, through a gateway |
| Data | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/billing-credit-triage-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://localhost:8094. To use a model, set `LLM_GATEWAY_URL` first. The request carries no API key and no model name, so the gateway must supply them.

## Technical details

- **Model use:** it names the problem type and drafts the reply. Without it, keyword rules and a template answer.
- **Privacy:** the gateway gets the screened ticket and a visitor address when one is known.
- **MCP:** `POST /mcp` offers `check_credit` and `triage_ticket`, with no tool that issues money. It does not see approvals made on the page.
- **State:** held in memory. A reload starts a fresh ledger.
- **Labels:** the page can show a model's reply while saying no model answered, if the reply names no problem type.
- **Limits:** there is no login, database, billing system or helpdesk link. An oddly shaped gateway reply can cause a server error. Redaction is not certified de-identification.
