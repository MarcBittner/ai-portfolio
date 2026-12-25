# One product edit, sent to four marketplaces

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A seller lists products on several marketplaces, and each has its own fields, rules and speed
limit. This app sends one catalog to four of them, explains failures and guards the stock count.

This demo is not hosted. Run it locally with the commands below. All products, orders and marketplaces are invented.

![The catalog with each marketplace's listing status](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/zentail-demo/docs/main.webp)

## Try it

1. Press **Publish whole catalog**. The queue drains, and each marketplace's rate limit slows its own lane.
2. Open the failed Tallowpost cell for Ceramic Table Lamp, press **Suggest fix**, then **Apply and retry**. The listing goes live.
3. Open the failed Meridian Market cell for the dish towel set and press **Submit a bad fix**. It is refused with the reason.
4. Open **Inventory and orders** and press **Run order burst**. Orders for 21 units meet 10 in stock, and stock stops at 0.
5. Press **Send signed order**, **Send the same event again** and **Send with bad signature**. The second is a duplicate and the third is refused. Press **Simulate a channel-side sale**, then **Repair drift** to send mismatched listings again.

## Screens

| Screen | What it does |
|---|---|
| Catalog to channels | Products, listing status per marketplace, fixes and recent jobs |
| Inventory and orders | Order burst, signed webhook, drift repair and audit trail |
| Platform | Generated deployment files, publish latency and an error budget |

## How the AI is kept honest

- **The marketplace rules decide.** A fix is checked by that marketplace's adapter before it is applied, whether rules or a model proposed it.
- **A model is opt-in.** It is asked when a server is set up and you tick **Ask a model instead**.
- **Stock is guarded in the database.** A burst order reduces stock in one conditional update, and a check keeps the count at zero or above.

![A listing error with a proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/zentail-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[FastAPI]
  A --> D[(PostgreSQL data and job queue)]
  D --> K[Worker]
  K --> G[Go adapters for four marketplaces]
  A --> G
  A -.optional.-> M[Model server]
```

## Stack

| Layer | Choice |
|---|---|
| Control plane | Python and FastAPI |
| Adapters | Go, standard library only |
| Data | PostgreSQL |
| Page | React and TypeScript built with Vite |
| Tests | pytest, Go tests and Vitest |

## Run it

Needs Go 1.22 or newer, Python 3.11 or newer, Node and an empty PostgreSQL database. Run the adapters in one terminal and the rest in another. The app clears its visitor data when it starts.

```bash
cd projects/zentail-demo/adapters
go run ./cmd/adapterd
```

```bash
cd projects/zentail-demo
export DATABASE_URL=postgresql://user:password@localhost:5432/channels
pip install -e ".[dev]"
cd web
npm ci && npm run build
cd ..
pytest -q
uvicorn channelhub.api:app --port 8080
```

## Technical details

- **Visitors:** data is seeded per session, with 20 products. Old sessions are removed, and **Reset demo** makes a new one.
- **Queue:** jobs are claimed with `FOR UPDATE SKIP LOCKED`. A rate-limited publish goes back to wait.
- **Error budget:** the target is 99 percent of publishes within 15 seconds. The first 150 events are seeded history.
- **Platform files:** made from templates, shown and not applied to any account.
- **Not included:** real marketplaces, sign in. The limits and timings are a model, not measurements of a real system.
