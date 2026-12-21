# Stablecoin supply ledger

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Turns raw stablecoin events from several chains into supply, holder and yield datasets that internal teams, finance and external partners can all rely on.

## What it shows

- **Supply, minting, burning, yield and liquidity** per chain, derived from a ledger of events, with holders summing back to supply.
- **Trust in the numbers.** Every run reconciles modeled supply to onchain state and runs data tests. A naive sum is shown next to it so the cost of each fault is visible.
- **Blockchain faults handled:** replayed events (idempotent by event id), reorgs (unfinalized events are orphaned, never deleted), and late data that arrives after finality (backfilled and counted as a restatement).
- **A public, versioned API.** `/v1` never loses or retypes a field; `/v2` only adds. `/v1/contract` and `/v2/contract` publish the schema.
- **Freshness targets and alerts** per chain.

## Try it

1. Open the page and press **Run pipeline** with all faults on. Ledger and onchain agree on every chain; the naive sum is off.
2. Turn off one fault at a time and run again.
3. Open `/v1/supply` and `/v2/supply` and compare, then `/v2/contract`.

## Technical details

- Python 3.11, FastAPI, SQLite (in memory). Events are one table keyed by id; supply and holders are SQL over it, excluding orphaned rows. Finality depth is per chain (4, 3 and 2 blocks).
- The event feed is synthetic and deterministic (seed 7); "onchain state" is the generator's canonical result, so the reconciliation is a self-check of the pipeline, not a read of a live chain.
- Amounts are integers with 6 decimals. No model calls.
- Tests: `pip install -e .[dev] && pytest`.
- Deploy: `Dockerfile`, port 8080, `/health`.
