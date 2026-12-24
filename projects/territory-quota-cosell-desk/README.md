# Territory Quota and Co-sell Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://territory-quota-cosell-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A salesperson has a quarterly target, a limited number of meetings left and partners who can only
take on so much. This app picks the deals to work now, shows how far they get towards the target,
and writes a short brief for each customer in English and Traditional Chinese.

**Live demo: [territory-quota-cosell-desk-demo.tanglement.dev](https://territory-quota-cosell-desk-demo.tanglement.dev)**

All customers, partners, prices and figures are invented.

![The territory screen with target, accounts and a customer brief](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/territory-quota-cosell-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The top row shows **Quarterly target** at NT$12.00M and **Still uncovered** at NT$3.82M.
2. Click the account marked **Blocked** with the note "Fix the late go-live before asking for more", then press **Log recovery plan**. It changes to **Work now** and the forecast rises to NT$9.24M.
3. Click the insurance account in the **Proof** stage and press **繁體中文**. The brief and the competitor note change to Traditional Chinese.
4. Under **Delivery partner**, pick the first partner in the list. It is refused, because that partner has not delivered in insurance.
5. Press **Deal slips to next quarter**. The plan is rebuilt and **Still uncovered** becomes NT$3.91M.

## What it does

| Part | What it does |
|---|---|
| Accounts | Eight deals with stage, odds and value, marked Work now, Later or Blocked with the reason |
| Forecast | Signed deals plus each planned deal times its odds, against the target |
| Brief | Yearly hours, saving and payback for one customer, in two languages |
| Competitor | What the customer is also looking at, and what to show them |
| Partners and systems integrators | Planned deals against free teams, pipeline and late go-lives |

## Why it is built this way

- **The plan is the best set that fits, not the biggest deals.** The app tries the combinations of open deals and keeps the highest odds-weighted value within the meetings left and each partner's free teams. Limit: odds, weeks and meetings per stage are fixed assumptions, not learned from past deals.
- **A deal without enough time left is blocked.** If its stage needs more weeks than the quarter has, it is left out of the plan and the forecast. Limit: the weeks left are a fixed sample value and do not count down.
- **A late delivery stops the next sale.** An existing customer with a late go-live stays blocked until a recovery plan is logged. Limit: one press logs it, and the plan itself is not written or checked.
- **Both languages carry the same figures.** Hours, saving and payback are calculated once and put into both texts. Limit: the saving assumes that 70% of the handling time is automated for each customer.
- **A partner without experience in the industry is refused.** The server checks this, and also refuses a planned deal when the partner has no free team. Limit: the partner's industries and team counts are typed into the sample data.

![A brief in Traditional Chinese with the delivery partner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/territory-quota-cosell-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules: plan, blocks, partner check]
  R --> T[Brief templates in two languages]
  T --> C[Business case]
  R --> S[(Accounts in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Planning | `rules.py`, using `itertools` from the standard library |
| Data | Sample accounts in memory, no database |
| Page | One HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer. The app opens on port 8080.

```bash
cd projects/territory-quota-cosell-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/python -m territorydesk
```

## Technical details

- **Sample quarter:** 11 weeks and 20 meetings left, a target of NT$12M, and three partners. The values are in `data.py`.
- **Tie-break:** when two sets have the same weighted value, the one with fewer meetings wins.
- **No model:** the briefs are templates filled with calculated figures.
- **Privacy:** there is no sign-in. All visitors share one state in memory. **Reset sample data** or a restart restores it.
- **Tests:** five tests cover the planning limits, the recovery plan, a slipped deal, the refused partner and the figures in both languages.
- **Not included:** a CRM connection, currency other than NT$, saved data, and sending the brief.
