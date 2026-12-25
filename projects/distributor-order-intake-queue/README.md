# Turn emailed purchase orders into priced lines

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://distributor-order-intake-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A supplier gets orders as emails, and someone has to type them into the order system. This
app reads an email, matches its lines to a price list, and holds what it is unsure of for a
person. It also shows how the order queue copes when a big new customer arrives.

**Live demo: [distributor-order-intake-queue.demo.tanglement.ai](https://distributor-order-intake-queue.demo.tanglement.ai)**

All customers, orders, items and prices are invented.

![An order email read into priced lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/distributor-order-intake-queue/docs/main.webp)

## Try it

1. The page opens on a plumbing order. Press **Read order**. The PEX tubing line says "needs a person".
2. Press the button for the red tubing under that line. It says "confirmed by you" and the order is ready to post.
3. Press **HVAC and roofing**, then **Read order**. The skylight line says "not in catalog".
4. Press **Run the surge**. With the default settings, 520 orders reach the simulated ERP with no duplicates and none lost.
5. Untick **fair share per customer** and run again to see existing customers wait. Untick **one ERP order per PO (unique key)** and run again to see duplicates.

## What it does

| Part | What it does |
|---|---|
| Sample buttons and text box | Holds the order email, which you can edit |
| Read order | Shows quantity, status, catalog item and any price for the lines it reads |
| Candidate buttons | Lets you pick the item for a line marked "needs a person" |
| Onboard a big customer | Runs a queue simulation with your settings |
| Result tiles and table | Shows orders in the ERP, duplicates, losses, retries and waits |

## How the AI is kept honest

- **A model choice waits for your click.** The server leaves that line unmatched and sends the choice as a suggestion. The limit: the click changes only the page, and no order is sent anywhere.
- **Rules settle the clear lines.** A line is matched when one item scores clearly best on words and sizes. The limit: some sizes are misread, and a "1 in" ball valve matches the 3/4 in one.
- **An unsettled line holds the order.** The limit: a line not written as a number and then a description is skipped, and a word such as "possible" can be read as a PO number.
- **A unique key stops double orders.** The simulated ERP accepts a customer and PO once, so a replay after a worker crash is blocked. The limit: the ERP is a table in the same database.

![The queue run with its results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/distributor-order-intake-queue/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Order reader and matcher]
  I -.->|unclear lines, if configured| M[Model gateway]
  A --> Q[Queue simulation]
  Q --> S[(SQLite in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| Queue | SQLite in memory |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` no suggestion is made and you pick the item yourself.

```bash
cd projects/distributor-order-intake-queue
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn orderintake.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Model call:** at most three per order. It gets up to 300 characters of the email's other text, the line and the options. No API key and no model name are sent. A forwarded caller address, if there is one, goes in an `x-visitor-id` header.
- **Queue:** leases of 30 seconds, a doubling delay after an ERP error, and after five tries the order can be set aside. Fair share picks the customer with the fewest orders marked as running, which includes a crashed one until its lease ends.
- **Waits:** at the default settings the existing customers' 95th percentile wait is 1 simulated second with fair share on, and 110 or more with it off.
- **Simulation:** time, ERP errors and worker crashes are simulated with a fixed seed. No real ERP is connected.
- **Catalog:** 22 items in four trades.
- **Input:** up to 2,000 characters.
- **Tests:** they cover the samples, the model's choice, the unique key, fair share and the API.
