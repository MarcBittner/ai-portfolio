# Commercial margin and forecast desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://commercial-margin-forecast-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![statsmodels](https://img.shields.io/badge/statsmodels-3f51b5)](https://www.statsmodels.org/)

A maker of connectors and sensors sells direct and through distributors. Its commercial team
needs to see which discounts give away margin, what demand is coming, which analytics
projects have paid off, and whether an old sales report can be switched off. This app puts
each of those on its own tab.

**Live demo: [commercial-margin-forecast-desk-demo.tanglement.dev](https://commercial-margin-forecast-desk-demo.tanglement.dev)**

All accounts, quotes, sales and projects are invented.

![The pricing and margin tab with flagged quotes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commercial-margin-forecast-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The **Pricing and margin** tab shows 25 of 420 quotes flagged and the money at stake.
2. Press **Override** on the top quote and type a reason. **Margin leaking** drops by that quote's amount.
3. Open **Demand forecast**, leave the family on Sensors, set **Price change %** to 5 and press **Run scenario**. Revenue falls a little and gross margin rises.
4. Open **Initiative value** and press **Confirm with Finance**. The amount moves from claimed to confirmed.
5. Open **Report migration**. **Retire legacy report** is disabled. Press **Include credit notes**, then **Retire legacy report**.

## Screens

| Screen | What it does |
|---|---|
| Pricing and margin | Revenue, margin, the largest flagged quotes with Re-quote and Override, and profit by channel and segment |
| Demand forecast | Monthly demand per product family, a 12-month forecast, its recent error, and a price what-if |
| Initiative value | Analytics and AI projects ranked by risk-adjusted return, with claimed and confirmed benefit |
| Report migration | The old sales query and the new one side by side, month by month |

## Why it is built this way

- **A quote is judged against deals shaped like it.** A regression sets the usual discount from volume, channel, segment and product family, and a quote more than five points above it is flagged. The account is not part of the model, and the table lists the 12 flags with the most money at stake.
- **The forecast shows its own error.** To score it, a Holt-Winters model is fitted without the last six months, then tested on them next to the guess "same month last year". This is one test window on invented seasonal data, so it says little about real demand.
- **Claimed and confirmed benefit are counted apart.** The server lets a benefit be confirmed for a live project and refuses a pilot or a proposal. There is no sign-in, so whoever can reach the app can confirm, with an amount chosen in the request.
- **The old report is retired after the totals match.** The server runs both queries again and refuses to retire while a month and channel differ by more than a cent. **Include credit notes** swaps in the new query itself, so in this demo the match follows by construction.

![The desk after working through the steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commercial-margin-forecast-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Seeded sample data] --> A
  A --> P[pandas and statsmodels: discounts and forecast]
  A --> S[(SQLite in memory: report queries)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, served by Uvicorn |
| Analysis | pandas, NumPy and statsmodels (least-squares regression and Holt-Winters) |
| Data | Seeded sample data; SQLite in memory for the report comparison |
| Page | One plain HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/commercial-margin-forecast-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn margindesk.app:app --port 8080
```

Then open http://localhost:8080. The API is listed at `/docs`.

## Technical details

- **Privacy:** there is no sign-in and no visitor separation. Reviews, confirmations and retirement are shared, so an override reason typed on the page is visible to other visitors until a reset, a restart or a newer review of that quote.
- **State:** held in memory. A restart or **Reset sample data** resets it for everyone.
- **Re-quote and override:** the server refuses an override with an empty or space-only reason. An accepted override removes that quote from **Margin leaking**. **Re-quote** records the decision and keeps the quote in that total.
- **Price what-if:** assumes constant elasticity and an average 12% discount off list price. The server takes price changes up to 20% either way and elasticity from -4 to 0.
- **Data:** 420 quotes, 36 months of demand for four product families, five initiatives and three months of invoice lines.
- **Tests:** flags, override rules, forecast error against the simple guess, a price-change limit, the retirement check and confirming live projects alone.
- **Not included:** sign-in, data imports, a real data warehouse.
