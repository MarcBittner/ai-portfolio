# Time-series storage lab: compaction, queries and two faults to fix

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tsdb-compaction-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A monitoring database collects readings all day, and its files pile up until queries slow and
memory grows. This app is a small version you can fill, tidy and break on purpose, then fix.

**Live demo: [tsdb-compaction-lab-demo.tanglement.ai](https://tsdb-compaction-lab-demo.tanglement.ai)**

All readings are invented by the app.

![Engine state after several batches](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tsdb-compaction-lab/docs/main.webp)

## Try it

The demo has one engine for all visitors, so another person can change what you see.

1. Press **Reset engine**, then **Write a batch** three times. The state panel lists the segments and compares encoded bytes with raw bytes.
2. Press **Run query**. On a first run it shows how many segments overlapped the range and how many were skipped.
3. Press **Compact now**. Segments merge, and it shows the duplicates resolved and the write amplification.
4. Press **Reproduce leak**, then **Apply fix, re-run**. The cache entries held drop from 300 to 32, and heap growth drops with them.
5. Press **Write a batch** twice, then **Reproduce stall** and **Apply fix, re-run**. Compare how long the write lock was held.

## What it does

| Part | What it does |
|---|---|
| Engine state | Segments with level, time range, points and bytes |
| Write metrics | Adds data for four series with late corrections, or resets the engine |
| Query by time range | Mean per five minutes over recent data |
| Compact | Merges one level into the next |
| Debug two production faults | Buttons that reproduce a memory leak and a compaction stall, and apply each fix |
| Requirements and the design choices behind them | Each choice with its cost |

## Why it is built this way

- **Columns, not rows.** Each series in a segment stores time steps and the XOR of neighbouring values as variable-length integers. How small that gets depends on the data.
- **Time ranges come first.** A query skips a segment whose range does not overlap, before decoding it.
- **With the fix, compaction merges outside the write lock.** It takes the lock to choose segments and again to swap the list. The demo does not guard against two compactions at once.
- **The result cache has a bound.** With the leak off, a new result drops the least recently used past 32. The leak switch removes the bound.

![Stall reproduced, with the time the write lock was held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tsdb-compaction-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Write] --> M[Memory table]
  M -->|20,000 points or flush| S[Segments by level]
  S --> C[Compaction]
  C --> S
  Q[Query] --> K{Result cache}
  K -->|miss| S
  K -->|miss| M
```

## Stack

| Layer | Choice |
|---|---|
| Engine | Go 1.22, standard library only |
| Page | One HTML file embedded in the binary, over a JSON API |
| Data | In memory |
| Tests | Go tests for the engine and the web API |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/tsdb-compaction-lab
go test ./...
go run ./cmd/server   # http://localhost:8080
```

## Technical details

- **Faults:** both are switches in this engine. Heap is read from the Go runtime after a forced collection, and the stall run times queries around a compaction.
- **Retention:** compaction drops points older than a set window from the segments it merges. The window is set through the reset route, not on the page.
- **Limits:** nothing is saved to disk.
- **Tests:** they cover newest write wins, segment skipping, retention, encoding size, the two cache modes, both lock modes and some web routes.
- **Not included:** a write-ahead log, several nodes, a query language. It is a teaching engine.
