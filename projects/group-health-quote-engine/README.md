# Group health quote engine

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://group-health-quote-engine.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An insurance broker sends a list of a client's employees and wants a price today. This app
prices a group of 2 to 50 enrolled employees on three health plans, shows the sums behind the
chosen plan, and holds the quote on problems such as a missing employee age.

**Live demo: [group-health-quote-engine.demo.tanglement.ai](https://group-health-quote-engine.demo.tanglement.ai)**

The companies, people and rates are all invented.

![Three plan prices for a bakery with the audit trail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/group-health-quote-engine/docs/main.webp)

## Try it

1. The bakery list is priced on load. Under **Audit trail**, open E09. Four children are listed and three are charged.
2. Press **Release the quote** with **Approved by** empty, and it is blocked. Type a name and press it again.
3. Under **Census**, pick the Design studio list. The quote goes on hold, with a reason for each problem row.
4. Return to the bakery. Press **Draft the note**, then **Show a bad draft being rejected**.
5. Press **Estimate** with the preset Silver PPO, MRI and $2,800 paid, which gives $500. Then press **Run the checks**.

## What it does

| Part | What it does |
|---|---|
| Quote a group | Prices an enrolled group of 2 to 50 on three plans, with holds and the chosen plan's sums |
| Write to the broker | Drafts an opening reply, with the figures added by code |
| What will this visit cost me? | Estimates a member's share of one visit |
| Does it get the right answers? | Runs checks on premiums, holds and drafts |

## How the AI is kept honest

- **The model is not sent the quote figures.** It gets the plan name and the broker's message, and code writes the figure block. The limit: figures the broker types in the message are sent along.
- **A model opening that fails a pattern check is replaced by a template.** The checks look for digits, some money words, listed promise words, some link forms, other plans' full names, empty text and more than 90 words. The limit: a number spelled as "fifty" passes, as can a promise or plan named another way.
- **Release prices the list again on the server.** It is blocked for a held quote or an empty approver name. The limit: the name is not verified, and the release is simulated.
- **The chosen plan shows each priced person's sum.** Each charged member lists base rate, age, area and group size factors. The limit: the rate model is simplified and is not a filed rate.

![A held quote with the reason for each row](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/group-health-quote-engine/docs/after.webp)

To use a model, set `LLM_GATEWAY_URL` to a gateway. With none set, the template opening is used and the page says so.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Census parser]
  C --> E[Pricing with the rate book]
  A --> E
  A --> N[Note checks]
  N -.optional.-> G[Model gateway]
  A --> V[Labelled checks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional chat completions gateway, called with urllib |
| Tests | pytest, with the FastAPI test client |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Run these from the repository root.

```bash
cd projects/group-health-quote-engine
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m quote_engine.evaluate
uvicorn quote_engine.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Rating:** rate book version 2027.1. Of each employee's children under 21, only the three oldest are charged. Amounts use decimal arithmetic, rounded to the cent for each member.
- **Holds:** they include a missing or unreadable employee age, a child aged 26 or over, an unrated ZIP, an employee id repeated exactly, fewer than 2 or more than 50 enrolled and participation under 70%.
- **Waived rows:** their ages and ZIP are not checked.
- **Privacy:** with a gateway set, a note request for a ready quote sends the plan name, the broker's message and a visitor id from the request, with fixed instructions. A release is returned to the page and not saved.
- **Failures:** if the gateway refuses the connection or returns an error status such as 500, the template opening is used.
- **Checks:** 3 premiums, 6 census hold cases and 10 drafts, labelled by hand. They test the code, not the model's writing.
- **Not included:** a database, real rate books, or sending a quote.
