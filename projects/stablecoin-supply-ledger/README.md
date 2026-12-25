# Stablecoin supply ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stablecoin-supply-ledger-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A finance team needs to know how much of a digital dollar exists on each blockchain, even
when the event stream repeats itself, changes its mind or arrives late. This app builds that
figure from raw events and checks it against the known right answer.

**Live demo: [stablecoin-supply-ledger-demo.tanglement.ai](https://stablecoin-supply-ledger-demo.tanglement.ai)**

The chains' events, accounts and amounts are invented. Nothing is read from a live chain.

![Supply by chain, with the ledger matching and a naive sum far off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stablecoin-supply-ledger/docs/main.webp)

## Try it

1. Open the live demo, leave **replayed events**, **reorgs** and **late events** ticked and press **Run pipeline**. Each chain shows ok, while the naive sum differs.
2. Untick **replayed events** and press **Run pipeline** again. The naive difference changes.
3. Untick **reorgs** too and run once more. With only late events left, the naive difference is zero.
4. Press the /v2/contract link to see which fields version two adds.

## What it does

| Part | What it shows |
|---|---|
| Ingest run | How many faults were put in and what the ledger did with each |
| Reconciliation: supply by chain | Onchain figure, ledger figure, naive sum and the differences |
| Data tests | Four checks on balances, holders and repeated ids |
| Freshness and alerts | How far each chain is behind its newest block |
| Public API | Supply, holder and yield data as JSON, with supply in two versions |

## Why it is built this way

- **A repeated event is not counted twice.** The event id is the table's primary key and a second copy is skipped. So is a different event reusing that id, or one sent again after a reorg dropped it.
- **A replaced block's events are kept.** A reorg marks the events from that block on as orphaned, and totals leave them out. Events already final are left as they are.
- **Late data is added and labelled.** A new event arriving after its block was final still enters the totals, and version two of the API counts such restatements by chain.
- **Each run is checked against the generator.** The right answer comes from the same program that makes the events, so this tests the handling of faults, not a real chain.

![Data tests and the freshness alert after a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stablecoin-supply-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Seeded event feed] --> L[Ledger]
  L --> D[(SQLite in memory)]
  D --> R[Reconciliation and data tests]
  D --> A[FastAPI /v1 and /v2]
  R --> P[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI, served by Uvicorn |
| Data | SQLite in memory |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/stablecoin-supply-ledger
pip install -e ".[dev]"
pytest -q
uvicorn supplyledger.api:app --port 8080
```

## Technical details

- **Events:** mint, burn, transfer and yield on three chains, made with a fixed random seed.
- **Finality:** an event is final once the chain head is 4 blocks past it on Ethereum, 3 on Base and 2 on Solana.
- **Freshness:** the target is 2 blocks. The Solana delay is set to 4 in the sample data, so an alert shows.
- **Amounts:** whole numbers with 6 implied decimals.
- **API versions:** `/v1/supply` returns chain, supply, finalized supply and decimals. `/v2/supply` adds the late restatement count and the head block. A test compares the two.
- **Shared state:** one ledger serves all visitors, and a run replaces it.
- **Not included:** sign-in, a database on disk, real chain reads and any language model.
