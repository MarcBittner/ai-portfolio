# One restaurant menu, published to every ordering channel

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://menu-channel-publisher-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A restaurant sells one menu on its website, a delivery marketplace, a kiosk and a menu board.
When a price changes or an item sells out, a channel that was not updated takes orders the
point of sale (POS) cannot accept. This app publishes the menu, shows which channels are behind
and lets staff settle a rejected order.

**Live demo: [menu-channel-publisher-demo.tanglement.dev](https://menu-channel-publisher-demo.tanglement.dev)**

The restaurant, the orders and the channels are invented.

![Channels showing an old price and one rejected order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/menu-channel-publisher/docs/main.webp)

## Try it

1. Press **Reset sample data**. The four channels are behind on the chicken sandwich price, and order DM-88217 reads as rejected for a price mismatch.
2. On that order press **Explain with AI** for a note, then **Send to kitchen at price paid**.
3. Press **Publish to all channels**. Under **Publish jobs**, the delivery marketplace is rate limited once and retries. The menu board job fails because one item name is too long.
4. In the short name box on the failed job, type Brisket Mac and press **Save and republish**. The first tile reads 0 of 4.
5. Choose Delivery marketplace under **Channel** and Waffle Fries under **Item**. Press **Mark sold out** under Waffle Fries, then at once press **Place test order**. It is rejected as sold out. After the channel catches up, the same button says the item is not offered.

## What it does

| Part | What it does |
|---|---|
| Tiles | Counts channels behind, open rejections among the latest 20 orders, retries and failed jobs |
| Orders into the POS | The latest orders, the reason for a rejection, a note and a way to settle |
| Test order | Orders one item at what a channel shows now |
| Menu on each channel | The master menu beside each channel's copy, with out of date cells marked |
| Publish jobs | The latest job for each channel with its attempts |

## Why it is built this way

- **Publishing is a queued job.** The button queues a job for each channel in PostgreSQL and returns, and a channel with a job still waiting gets no second one. A background thread claims due jobs with `FOR UPDATE SKIP LOCKED`.
- **Bad data is not retried.** A name over the channel's limit fails the job at once. A simulated rate limit is retried.
- **Repeats are absorbed.** A second publish joins the job still waiting for that channel. A menu identical to the last publish is not sent. An order id repeated on one channel is stored once.
- **The POS checks each order against the master menu.** A sold out item or a paid price that differs from the current price plus the channel's markup rejects the order, and the first such line is reported.
- **The model note gets a narrow check.** It must contain the order id, the channel and the item name. Its stated cause and numbers are not checked. A note that fails the check gives a fixed note instead, and the screen says which you are reading. Some malformed replies end in a server error.

![A failed publish job asking for a shorter name](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/menu-channel-publisher/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> P[(PostgreSQL)]
  W[Worker thread] --> P
  W --> C[Simulated channel menus]
  A -.->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | PostgreSQL through psycopg, hand written SQL |
| Web | React 18, TypeScript, Vite |
| AI | An optional gateway with a chat completions endpoint |
| Tests | pytest, with the API tests on a real PostgreSQL |

## Run it

Needs Python 3.11 or newer, Node (the container uses version 22) and a PostgreSQL database you can erase.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/menu-channel-publisher
export DATABASE_URL=postgresql://localhost/menupub
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web && npm ci && npm run build && cd ..
python -m menupub
```

Open http://localhost:8080 in a browser.

## Technical details

- **Erases data:** starting the app, the tests or **Reset sample data** drops and rebuilds its tables, so point it at a throwaway database.
- **Access:** there is no sign in, and visitors share one copy of the data.
- **Channels:** simulated as rows in the same database. There are no partner connections.
- **Model:** when set, it receives the order id, channel, item, error code and error message. The gateway also gets a network address for the request.
- **API:** the framework's interactive pages are at `/docs`, and `/health` reports the queue depth.
- **Not included:** several restaurants, a separate worker process or schema migrations.
