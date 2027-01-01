# Empty shelf or weak demand?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://empty-shelf-or-weak-demand.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A brand sold less last month, and someone has to say why. Did shoppers want it less, or could they not buy it
because it was out of stock? This app reads three stores' daily sales files and splits the fall into its causes, in dollars.

**Live demo: [empty-shelf-or-weak-demand.demo.tanglement.ai](https://empty-shelf-or-weak-demand.demo.tanglement.ai)**

The brand, products, stores and all figures are invented.

![One sentence explaining the drop, above a chart of its causes in dollars](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/empty-shelf-or-weak-demand/docs/screenshot.png)

## Try it

1. Press **Explain the drop**. The page says sales are down 11 percent, and about half of that was an empty shelf.
2. Under **What counts as a normal week?**, choose **the same weeks last year**. Demand now "may be chance", and $9,315 cannot be separated, because one product is too new to have a last year.
3. In the chart, press **Could not be bought**. Its rules open, each with the SQL that runs.
4. Open **How often is it right? The 60 made-up cases** and read the ones it gets wrong.

**Take the 4-step tour** walks the same path. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| One meaning first | Compares the same days in all three stores, at the price the shopper paid, without canceled or refunded orders |
| The steps | Different counting, could not be bought, promotion ended, price, demand, not explained. They add up to the whole change, to the cent |
| The sentence and actions | One sentence to read aloud, and up to three things to do, largest dollars first |
| What it cannot tell | A missing stock file, a product too new, or a promotion and an empty shelf on the same days are kept apart |
| CSV | The steps with the rules behind them |

## Why it is built this way

- **An empty shelf is not weak demand.** A day without stock is filled in from normal days of the same weekday, price and promotion. Shoppers who took the other size, or came back later, are taken off again.
- **Rules are written once.** `rules.sql` holds each rule as a name, a sentence and the SQL. The page shows that same SQL.
- **The range is tested, not assumed.** Days that did have stock are hidden and estimated. With the starting choice, the truth fell inside the range 91 times in 100 for hidden days, and 90 for hidden weeks.
- **It was scored on planted causes.** 60 made-up cases were written before the method:

| Normal weeks | Right | Wrong | Cannot tell | Empty shelf called weak demand |
|---|---|---|---|---|
| Last eight weeks | 49 | 3 | 8 | 0 of 18 |
| Without promotion and empty days | 50 | 2 | 8 | 0 of 18 |
| Same weeks last year | 39 | 2 | 19 | 0 of 18 |

Last year, like the starting choice, leaves promotion and empty days out. I made that change after a first count, so its row is not a blind result.

Six of the "cannot tell" cases were built so that nobody could. Last year cannot judge new products. It was closest on the size of the empty-shelf loss (off by 11 percent on average, against 15 and 18).

**Where it is weak:** in the invented month, $33,099 of sales were planted as lost. The page says $39,885, and its range starts above the truth. The range covers the error in what would have sold, not the guess about shoppers who switched or waited.

![The 60 cases with the planted cause beside the cause the method named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/empty-shelf-or-weak-demand/docs/detail.png)

## Who runs it this way

Public sources, opened on 1 January 2027:

- [Vendor sales](https://raw.githubusercontent.com/amzn/selling-partner-api-models/main/schemas/reports/vendorSalesReport.json): ordered revenue, shipped revenue and shipped cost of goods are three figures, described as adjusted for returns. The invented online file uses these field names.
- [Vendor inventory](https://raw.githubusercontent.com/amzn/selling-partner-api-models/main/schemas/reports/vendorInventoryReport.json): the out-of-stock rate is counted by page views, and sellable stock can be negative because of back orders.
- [Seller sales and traffic](https://raw.githubusercontent.com/amzn/selling-partner-api-models/main/schemas/reports/sellerSalesAndTrafficReport.json): ordered and shipped sales sit side by side.
- [Report types](https://developer-docs.amazon/sp-api/docs/report-type-values-analytics): a weekly vendor sales report starts on a Sunday and ends on a Saturday.
- [The store chain's week](https://www.8thandwalton.com/blog/understanding-the-walmart-calendar) runs Saturday to Friday, says a trade page, not the chain itself.
- [Store sales](https://developer.walmartdataventures.com/psp-bi-link/page/learning-store-sales) also hold pickup and delivery orders. The page does not say whether returns are taken out, and nothing here assumes it.
- Trade sources say the [video shop's headline figure](https://www.dashboardly.io/post/what-is-gmv-on-tiktok-shop-and-why-its-not-your-revenue) includes canceled and refunded orders.
- [Sales under an empty shelf are cut-off demand](https://arxiv.org/abs/2505.16319): first recover the demand, then forecast.

The chain's count of stores with stock is an assumption of the made-up files.

## Architecture

```mermaid
flowchart LR
  F[Made-up daily files] --> D[(DuckDB in memory)]
  R[rules.sql] --> D
  D --> P[Python: ranges, sentence, actions]
  C[60 cases and hidden-day test, counted at build] --> P
  P --> A[FastAPI] --> B[One page]
```

## Stack

| Layer | Choice |
|---|---|
| Data work | SQL in DuckDB |
| Service | Python 3.11, FastAPI |
| Page | HTML, CSS and JavaScript, no build step |
| Tests | pytest, ruff |

## Run it

Needs Docker.

```bash
docker build -t empty-shelf-or-weak-demand .
docker run --rm -p 8080:8080 empty-shelf-or-weak-demand
```

Then open http://localhost:8080. Without Docker, with Python 3.11:

```bash
pip install -e ".[dev]"
pytest -q
python -m uvicorn shelfdrop.main:app --port 8080
```

## Technical details

- **Privacy:** no sign-in and no upload. The one choice stays in the visitor's browser.
- **Limits:** built and tested on DuckDB only. No language model.
- **Data:** `world.py` makes the files from fixed seeds and keeps the planted truth apart from the method.
- **Tests:** steps sum to the cent, reserved stock counts as empty, refunds leave by order day, and unmeasurable cases are never called demand.
- **Assumptions:** a normal weekday can stand for a missing one. One price response serves all products.
- **Left out:** advertising, share of search and forecasting. Each is a separate question.
- **Main choice:** steps change one thing at a time in a fixed order. Averaging over all orders was not taken, because one stated order is easier to defend in a review. The page shows what turning two steps moves.
- **At ten times the size:** the SQL would run in a warehouse on a schedule, and the page would read stored steps.
- **People's data:** none is held. Real sales files would be held under each store's data terms.
