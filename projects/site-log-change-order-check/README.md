# Site log checked against the change order

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-log-change-order-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Builders log work daily and bill extra work by change order. When the two disagree, work
goes unpaid or the owner pays for work nobody recorded. This app compares them.

**Live demo: [site-log-change-order-check.demo.tanglement.ai](https://site-log-change-order-check.demo.tanglement.ai)**

All jobs, people, quantities and prices are invented.

![A checked job with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-log-change-order-check/docs/main.webp)

## Try it

1. The page opens on **Harbor Point, Building A**, already checked. The log shows 22 more sheets of drywall than the order covers, and 70 lf less conduit than it claims.
2. Click a finding. Its lines are highlighted in the change order and the daily log.
3. Type a name and press **Approve change order**. It is refused. Add a reason of 15 characters or more and press it again.
4. Press **Mill Street Lofts**. Log lines 2 and 3 never name a material. A model is asked to place them. If none answers, they are flagged as unread.
5. Press **Run the labelled cases**. Then pick a rule under **Switch off a rule** and run them again to see the failure.

## What it does

| Part | What happens there |
|---|---|
| Change order | One item per line: item, quantity and unit, unit price |
| Daily log | Plain sentences, which you can edit before pressing **Check quantities** |
| Source lines | Both texts, numbered, with a finding's lines highlighted |
| Sign off | Approve the change order or send it back |
| All jobs | The four sample jobs, checked by rules alone and sorted by money in question |
| Test the rules | Twelve labelled cases, with a switch to turn a rule off |

## How the AI is kept honest

The model is optional. It is only asked about quantities in entries where the code finds no material.

- **Quantities and sums come from code.** The model is asked for a line number or the word none, and code reads the quantity and unit from the log text. Limit: a quantity written as a word, such as "twelve sheets", is not read, nor is "22 more sheets".
- **The model can place an entry only on an offered line.** Offered lines share the entry's unit. Limit: a wrong choice among the offered lines is accepted.
- **Findings carry line numbers.** Each points at change order lines, log lines or both. Limit: a claim with no work in the log has no log line to show.
- **Approving over a blocking finding needs a reason.** Findings for too much built, too little built, nothing built and work not on the order are blocking. The server asks for 15 characters or more, not counting spaces at either end. Limit: the name and the reason are not verified, and the other findings need no reason.
- **Some deliveries and exact repeats are not added up.** A line with a delivery word such as "delivered" is set aside. A line with a quantity that repeats an earlier one, ignoring case and extra spaces, is not added again. Limit: "Unloaded 80 sheets of drywall" counts as installed, "Delivered and hung 50 sheets" is not counted, and two real identical entries count once.

![A change order approved over its findings, with the reason recorded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-log-change-order-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Read order and log]
  R <-->|unnamed entries| M[Model gateway, optional]
  R --> C[Compare rules]
  C --> F[Findings with line numbers]
  F --> S[Sign off, held in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | one static HTML file with inline script |
| Model | optional, over HTTP to a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, Ruff, and the labelled cases in `evals.py` |

## Run it

Needs Python 3.11 or newer. No keys.

```bash
cd projects/site-log-change-order-check
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m sitelog.evals
uvicorn sitelog.api:app --port 8080
```

Then open port 8080. To use a model, set `LLM_GATEWAY_URL` before the last command. A missed gate makes the evaluation exit with status 1.

## Technical details

- **Privacy:** there is no database. Checks, log entries and cached model prompts are held in memory. A gateway receives fixed instructions, the offered lines' numbers, names and units, the log entry, and the visitor's address.
- **Input:** a change order over 8,000 characters or a log over 20,000 is refused with status 422. So is a line over 240 characters, or more than 80 lines once blank ends are trimmed.
- **Matching:** the material words cover drywall, conduit, concrete, firestop, rebar and guardrail.
- **Model use:** at most four quantities per check are put to the model or its cache. A model reply in an unexpected shape, such as null text, can cause a server error. So can a gateway address without `http`.
- **Not included:** photos, voice notes, estimates, accounts or saved records.
