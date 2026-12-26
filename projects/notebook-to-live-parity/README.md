# Notebook to live parity

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://notebook-to-live-parity-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Rust](https://img.shields.io/badge/Rust-000000?logo=rust&logoColor=white)](https://www.rust-lang.org/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A trading signal that reads headlines looks great in the researcher's notebook and earns little
once it runs live. This page replays both, finds which line of code causes which part of the
difference, and says whether the live version may be released.

**Live demo: [notebook-to-live-parity-demo.tanglement.dev](https://notebook-to-live-parity-demo.tanglement.dev)**

The tokens, headlines and prices are invented.

![The verdict, the two profit curves and the causes of the gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/notebook-to-live-parity/docs/screenshot.png)

## Try it

1. The page opens on **Do not release**: the notebook says +$45,778, the live port earns +$3,219. In the first row press **Show a case**. The notebook went long on a headline that arrived 3 minutes after the decision.
2. Press **Correct** in a row and watch the gap shrink, or **Correct all** for the rest. Both sides now earn +$5,816 and agree on each bar. The verdict stays red, because the port forgets everything on a restart.
3. Press **Stop and restart**. 50 later decisions come out wrong, and a short position stays open unknown to the engine.
4. Choose **loads the last snapshot**, tick **damage the last snapshot first**, and press **Stop and restart** again. The broken snapshot is refused, the older one is used, and later decisions are right. The verdict turns to a shadow run without money.
5. Set **Delay it must survive** to `5`. The verdict becomes **Hold**: the signal pays only up to 4 minutes more delay.

## What it does

| Part | What it does |
|---|---|
| Verdict | Release, hold or stop, with the reason |
| Where the gap comes from | Five causes with file, line, dollars and the bars each one settles |
| One decision, both sides | The headlines, scores and price move each version used at one bar |
| Restart drill | Stops the live engine at a chosen time and compares the rest with an uninterrupted run |
| Release check | Five tests, the delay alert to set, and the settings |
| Check your own signal | Takes your headlines, prices and word weights as CSV |

## Why it is built this way

- **The Rust port is checked against separate programs.** `research/prototype.py` and `research/corrected.py` compute the same signal in pandas, and the Rust results must match them bar by bar. The limit: this holds for the sample at the default settings.
- **The live version is a real event loop.** `engine/src/live.rs` takes headlines and bars in order of arrival and holds only the past. The limit: it replays files and is not connected to a feed or a venue.
- **Shares of the gap sum to the gap.** Causes interact, so each share is the average effect over the orders in which the open causes can be corrected. The limit: a share is not what you gain by correcting that one cause first.
- **A restart has to be proven.** The state is saved with a checksum, the event log is replayed with an overlap, and repeated events are ignored. The release check stops the engine at 24 times across the run. The limit: the stops fall between bars, and the snapshot stays in memory.
- **A small profit is not called an edge.** The verdict shows the daily average with its standard error. The limit: this treats days as independent, and the sample has 14.

![One decision: the notebook used a headline that had not arrived](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/notebook-to-live-parity/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  R[research: pandas programs and training] -->|golden files| T[Rust tests]
  S[FastAPI: page and sample files] --> P[React page]
  P --> W[Web worker]
  W --> E[Rust engine as WebAssembly]
  E --> N[batch.rs: notebook way]
  E --> L[live.rs: event by event]
  E --> D[drill.rs: stop and restart]
```

## Stack

| Layer | Choice |
|---|---|
| Engine | Rust, compiled to WebAssembly, with `serde_json` |
| Research | Python 3.11, pandas, scikit-learn |
| Page | React 18, TypeScript, Vite |
| Server | FastAPI, Uvicorn |
| Tests | cargo test, pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11, Node 22 and Rust with rustup.

```bash
cd projects/notebook-to-live-parity
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cargo test --release
rustup target add wasm32-unknown-unknown
cargo build --release --lib --target wasm32-unknown-unknown
cd web
npm ci
npm test
npm run build
cp ../target/wasm32-unknown-unknown/release/parity_engine.wasm dist/
cd ..
pytest
uvicorn paritydesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Signal:** a headline counts for 60 minutes. The sum of word weights is scaled by the last 192 bars, with no position before bar 96. The position is held until the next bar.
- **Model:** a logistic regression on single words, trained on 40 earlier invented days by `research/train.py`.
- **Money:** one position is $100,000. A change costs 5 basis points by default. Fills at the close, no slippage.
- **Privacy:** your files are read in the browser tab and are not sent to the server.
- **Limits:** up to 60,000 bars and 20,000 headline rows. A symbol needs more than 96 bars. The live engine keeps the id of each story it has seen.
- **Tests:** late arrival, edits, scaling, costs and word splitting are checked against numbers worked out by hand.
- **Not included:** other signal shapes, order handling, saved runs and sign-in.
