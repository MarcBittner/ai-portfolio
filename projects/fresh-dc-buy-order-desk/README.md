# A morning buying desk for fresh food

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fresh-dc-buy-order-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A produce buyer decides what to buy each morning. Too little empties shelves, too much spoils. This app proposes orders, flags
the doubtful ones and lets the buyer decide.

**Live demo: [fresh-dc-buy-order-desk.demo.tanglement.ai](https://fresh-dc-buy-order-desk.demo.tanglement.ai)**

Products, suppliers, shipments and later demand are all invented.

![The buying desk with proposed orders and their flags](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fresh-dc-buy-order-desk/docs/main.webp)

## Try it

1. Under **1. Tell it what you know**, press **Read my note** for the late avocado truck, then **Apply and recalculate**. It shows the old and new order.
2. On Strawberries, where last week ran well above the forecast, press **Use recent rate**, then **Approve**.
3. Baby spinach is on hold because its count is old. Check the number in **Counted cases**, then press **Confirm count**.
4. Press **Accept all lines with no flags**, then **Score my orders against the system's**. The table shows cases short and cases wasted for both.
5. Under **4. Eval and release gate**, pick `stale_count_hold` in **Switch a safeguard off** and press **Run the eval**. The gate fails and names the case.

## What it does

| Part of the page | What it does |
|---|---|
| Tell it what you know | Reads a buyer's note into one proposed change: demand percent, days late or a counted number |
| Review the proposed orders | One card per product with its forecast, flags and the working. A held card asks for a count before it shows an order box |
| Play the next days | Plays your orders and the proposals against the same later demand |
| Decision log | Shows the last 30 approvals, overrides, applied notes and counts, newest first |
| Eval and release gate | Runs labelled cases, with one safeguard switched off if you choose |

## Why it is built this way

- **A note's change is checked against its words.** A model or a rules parser proposes one change, and code keeps it if the note has a word for that one product, the number appears in it, and the number is in range. Days late may be written as a word up to five. The buyer applies it. The limit: this is word matching. Cherry tomatoes read as Roma tomatoes, "12.5%" can pass as 5, and direction and kind are not checked.
- **An old count holds the order.** A count older than 36 hours blocks approval until a count is confirmed. The limit: confirming the old number unchanged releases it, and so does applying a counted number from a note.
- **Changing a proposed order takes a reason.** An order that differs from the proposal is refused without one of six reasons. A quantity larger than can sell within shelf life needs a second yes that accepts the waste risk. Orders above 5000 cases are refused. "other" needs no text.
- **Out-of-stock days are left out of the forecast.** The limit: the sample data marks them by hand, and only sweet corn has any.

![A buyer's note turned into one proposed change, before it is applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fresh-dc-buy-order-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Desk: one per session id]
  D --> F[forecast.py]
  F --> S[(Sample data in data.py)]
  A --> N[notes.py]
  N -.->|optional| M[Chat completions endpoint]
  N --> R[Rules parser]
  A --> E[evals.py]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional chat completions endpoint for reading notes |
| Data | Invented, in Python; state in memory |
| Tests | pytest and the labelled cases |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/fresh-dc-buy-order-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m buydesk.evals            # exits 1 if a case fails
uvicorn buydesk.api:app            # http://127.0.0.1:8000
```

With `LLM_GATEWAY_URL` set and **Use the language model** ticked, notes go to `/v1/chat/completions` there, with no API key or model name. If the model does not answer, or its change fails the check, the rules parser reads the note. A reply of another shape can fail the request.

## Technical details

- **The sum:** the proposed order is expected demand until the following order can land, plus safety stock, minus stock on hand and inbound, limited to what can sell within shelf life and floored at zero. The forecast is a weekday-adjusted average of the last four weeks, scaled by a promotion or an applied demand note.
- **Flags:** recent sell-through far from the forecast (not checked while a note changes demand), waste risk, running short, promotion, old count and out-of-stock days. The last one is information only, so **Accept all lines with no flags** still takes that line.
- **Scoring:** one synthetic demand path, from the sample stock on hand. A count you confirm does not change that starting stock. It does not measure forecast accuracy.
- **Eval:** the labelled cases call no model.
- **Privacy:** state is held in memory per session id, which the page keeps in the browser's session storage, for up to 200 sessions. A restart clears it.
- **Not included:** a trained forecasting model, supplier minimums, truck fill, price, lot ageing, a database or sign-in.
