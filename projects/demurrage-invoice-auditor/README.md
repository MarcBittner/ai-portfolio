# Freight invoice auditor for demurrage and detention

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://demurrage-invoice-auditor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Late containers cost shippers fees, and those bills can be wrong. This app checks one
carrier invoice against two event feeds and shows the rule behind each disputed charge.

**Live demo: [demurrage-invoice-auditor.demo.tanglement.ai](https://demurrage-invoice-auditor.demo.tanglement.ai)**

The data is invented.

![The audited invoice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/demurrage-invoice-auditor/docs/main.webp)

## Try it

1. Press **Audit invoice**. It shows $10,890 billed, $3,640 to dispute and $400 that needs a person. Line L3 opens day by day, with three days on a customs hold owed nothing.
2. Click line L9. The feeds give different pickup dates, so it goes to review.
3. Press **Read the notice** for the yard-full advisory already in the box, then **Apply and re-audit**. The amount to dispute moves to $4,240. Press **Vague advisory** and **Read the notice** again: there is nothing to apply.
4. Press **Draft the dispute**, then **Try sending with no approver**, which is refused. **Approve and send (simulated)** holds L9 back.
5. Press **Run the eval**, then **Show the log**.

## What it does

| Part | What it does |
|---|---|
| Audit the invoice | Marks each of 11 lines correct, dispute or review, with the reason for a dispute or review |
| What the data feeds sent | Drops repeated known events, lists unknown codes, and lists conflicts on availability, pickup and return dates |
| A notice arrives as plain text | Turns a terminal notice into a dated exception that a person can apply |
| Dispute the overcharges | Drafts a letter from the disputed lines and simulates sending it |
| Does the audit hold up? | Runs the hand-labelled checks and shows the log |

## How the AI is kept honest

With `LLM_GATEWAY_URL` set, a model reads notices and writes the letter's opening. Without it, date rules and a template do both.

- **Amounts come from plain rules.** `rules.py` does the pricing. Limit: model-read dates, once applied, change the amounts.
- **A proposed date is looked for in the notice.** Code also checks the type, a word such as "appointment", and an end at most 14 days after the start. If the connection is refused or a proposal fails a check, date rules read the notice. Limit: the checks do not read meaning. "Extra empty return appointments are available on November 11" is proposed as a day with none. In "November 11 - 3 gates shut", 3 reads as a day.
- **The letter's dollar figures are compared with the audit.** A draft from a model that lacks the disputed total is replaced by the template. Limit: "77 dollars" or "$11" (the line count) passes, cents are dropped, and a computed amount in the wrong place passes.
- **Pickup and return dates that disagree can hold a line.** If they give different amounts, the line is marked review and left out of the disputed total, unless it is already a duplicate or late. Limit: customs hold and release dates from the two feeds are merged, not compared.
- **Sending needs a name.** Limit: the name is not verified, and no message leaves the app.

![A notice applied to the audit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/demurrage-invoice-auditor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Terminal and carrier feeds] --> I[Ingest and compare] --> R[Audit rules]
  N[Notice text] --> M[Model or date rules] --> C[Date checks] --> P[Person applies] --> R
  R --> L[Letter draft] --> K[Letter checks] --> S[Named approval, simulated send]
  S --> G[Hash-chained log]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI, Pydantic and Uvicorn |
| Page | one static HTML file with inline script |
| Model | optional, over HTTP to a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or later and bash. It serves on port 8091 unless `PORT` is set.

```bash
cd projects/demurrage-invoice-auditor
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Free time:** four free days. Closures and, for detention, days with no return appointment are free.
- **Whole-line disputes:** a line that overlaps an earlier one for the same container and charge, or an invoice issued more than 30 days after the last billed day. Otherwise, a missing start or end event sends the line to review.
- **Privacy:** state is held in memory for up to 50 sessions.
- **Log:** an edit that leaves the old hash is detected. The hash has no key, and removing the newest entries is not detected.
- **Data:** the eval covers 16 invoice lines and 4 notices labelled by hand in `truth.py`.
- **Limits:** the tariff is made up. A model reply in an unexpected shape, such as null content, can cause a server error.
- **Not included:** a database or accounts.
