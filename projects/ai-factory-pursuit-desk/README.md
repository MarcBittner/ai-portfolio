# AI Factory Pursuit Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-factory-pursuit-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Some companies already hold electric power that could run AI computers. This desk helps a sales
team see what factory-built computing units would be worth to such a company, how soon they could
run, and whether a deal is as close to signing as the team says.

**Live demo: [ai-factory-pursuit-desk-demo.tanglement.dev](https://ai-factory-pursuit-desk-demo.tanglement.dev)**

The companies, sites, prices and notes are all invented.

![The territory totals, the account table, and one account opened below it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-factory-pursuit-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The team calls $2,179M as "Commit", and the evidence supports $998M. Three of six accounts are called too high.
2. Click **Cierzo Wind Holdings**. First compute takes 7 months, against 30 for a conventional campus. The team calls it "Commit", but the evidence supports "Best case".
3. Under **What the buyer said or did**, type "Board vote set for March 12" for **Decision process** and press **Record evidence**. Then type "Counsel sent redlines" for **Paper process** and press it again. The account now supports "Commit", and the supported total rises to $1,732M.
4. Set **Modules** to 6 and **Discount %** to 14, then press **Update terms**. The desk answers "Cannot quote", because the site's power holds five modules. Set **Modules** back to 3.
5. Pick a **Reader** and press **Draft brief with AI**. The line below the text says who wrote it and what the check found.

## What it does

| Part | What it shows |
|---|---|
| Totals | Value the team calls "Commit", value the evidence supports, a weighted total and the number of accounts called too high |
| **Strategic accounts** | The call and the supported category side by side for six accounts |
| **Speed to compute** | Months to first compute, factory-built against a conventional campus, and what the head start is worth |
| **Deal structure** | List price, value after discount, who must approve, and a stop when the power is too small |
| **Qualification (MEDDPICC)** | Eight points a deal needs, each confirmed, partial or missing, with the note behind it |
| **Executive brief** | A short text for one of three readers |

## How the AI is kept honest

- **The model writes words, and code does the sums.** Sizes, dates, values and categories are worked out before the model is asked. It gets eight finished facts. The planning figures behind them are invented.
- **A draft with a figure from elsewhere is thrown out.** Code compares each number with the deal sheet. It compares the number and not its meaning: "Payback in 48 months" passed in a test, because 48 is the site's megawatts.
- **A draft that speaks as if the modules exist is thrown out.** Words such as "installed" and "already" trigger it. This is a short word list, so "up and running today" passed in a test.
- **The desk still answers without a model.** If no model replies, or a draft fails, you get a standard brief built from the same facts. The page names the source and the reason.
- **The supported category comes from evidence, not from the call.** "Commit" needs eight confirmed points and power within 12 months. The desk does not judge the note: any three words confirm a point.

![An executive brief with its source and the result of the check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-factory-pursuit-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[rules.py: sizing, evidence, pricing]
  A --> D[(data.py: accounts in memory)]
  A --> I[ai.py: facts, draft, check]
  I -->|eight facts| M[Model gateway, optional]
  I -->|draft fails or no reply| T[Standard brief]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | HTML, CSS and JavaScript files, no build step |
| Data | Python objects in memory, no database |
| AI | A chat model behind a gateway, called with the standard library |
| Tests | pytest with the FastAPI test client, `ruff` for style |

## Run it

Needs Python 3.11 or newer. It works without a model: briefs then read "Standard brief (no model)".

```bash
cd projects/ai-factory-pursuit-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=   # optional: address of a chat gateway
python -m pursuitdesk
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

- **Forecast weights:** 10% for "Pipeline", 35% for "Best case" and 80% for "Commit".
- **Approval:** discounts up to 5% stay with the account executive and up to 12% go to sales leadership. Above that, the chief executive and finance decide. The desk names the approver and does not ask for a sign-off.
- **Head start:** the money value multiplies the months saved by a planned monthly margin. Price and use are fixed assumptions.
- **Privacy:** no sign-in. Visitors share one set of accounts, and a restart or **Reset sample data** restores it. A brief sends the facts, the account name and the visitor's network address to the gateway, if one is set.
- **Undo:** a recorded point can be overwritten but not removed, except by a reset.
- **Tests:** they cover sizing, forecast evidence, pricing limits, the draft checks and the standard brief.
- **Not included:** adding accounts, a link to a sales system and sending the brief.
