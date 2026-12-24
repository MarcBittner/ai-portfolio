# In-app QPS shaper

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://in-app-qps-shaper-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Ad buyers cap how many bid requests a second they take from an ad exchange, so the exchange drops
most requests from mobile apps. This desk is for the people who run that traffic. It picks the
requests to send. When bids stop, it also says whether the buyer left or the exchange's own SDK
broke the request.

**Live demo: [in-app-qps-shaper-demo.tanglement.dev](https://in-app-qps-shaper-demo.tanglement.dev)**

All apps, buyers, prices and traffic are invented.

![The desk after a faulty SDK config, with the cause named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/in-app-qps-shaper/docs/screenshot.png)

## Try it

1. Press **Push SDK config 84**. The clock moves on by 20 minutes and revenue falls. The card **Our own SDK broke the request** names the inventory, the missing field and the bid rate with and without it.
2. Press **Roll back config 84**. The signal-aware shaper is back to normal. The bid-rate learner still earns less, because it stopped sending this inventory and gets no new evidence.
3. Press **Compare retest shares**. The table shows what each share costs in a quiet hour and what it saves when a buyer comes back. Press the **Use** button in the marked row.
4. Press **Back to minute 20**, then **Buyer pauses iOS campaigns**. The same bids stop, and the card gives another cause: **The buyer bids less**.
5. Under **Check one request**, load an **Example** or paste your own, and press **Check request**. You see the reason codes, who can fix them, and which buyer would get it.

## What it does

| Part | What it does |
|---|---|
| Revenue per minute | Replays one hour under three ways to use the caps, on the same traffic |
| Where each buyer's cap goes | Offered and sent requests, bid rate and worth per segment. You can edit the cap and the retest share |
| How much of the cap should go to retests? | Compares six shares over a quiet hour, an SDK fault and a buyer pause |
| Check one request | Checks and repairs an OpenRTB request, and shows what would leave the exchange |

## Why it is built this way

- **A broken request is counted apart from a complete one.** The shaper keeps a second estimate for iOS requests without the SKAdNetwork data an install buyer needs. A fault fills that estimate and leaves the old one alone, so a rollback counts at once. Only this one signal is tracked.
- **Dropped inventory gets a second look.** A share of the cap goes to retests, most of it to segments that used to earn more than the cut. The desk picks the share with the smallest loss in its worst hour, as a mean over different traffic.
- **A buyer's change is seen fast, noise is not.** After 40 sends a segment is judged against its known bid rate. At four standard errors the old evidence is dropped. A smaller change takes longer to show.
- **The gate repairs only what a server may repair.** It removes an IDFA that came without permission and replaces a wrong bundle. Missing SKAdNetwork data is reported to the SDK team, because only the app can show a signed ad.
- **Consent is read per buyer.** The gate decodes the TCF string and checks storage consent and the buyer's vendor ID.

![After the rollback, with the comparison of retest shares](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/in-app-qps-shaper/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI static server] -->|page and core.wasm| P[React page]
  P <-->|JSON| W[Web worker]
  subgraph Go[Go core as WebAssembly]
    G[Gate: OpenRTB, app-ads.txt, consent] --> S[Segments] --> A[Cap allocation] --> M[Invented buyers and auction]
    M -->|bids and wins| E[Estimates] --> A
  end
  W <--> Go
```

## Stack

| Layer | Choice |
|---|---|
| Core | Go, compiled to WebAssembly, run in a web worker |
| Page | TypeScript, React, Vite |
| Server | Python, FastAPI, Uvicorn |
| Tests | Go tests, Vitest, pytest |

## Run it

Needs Docker.

```bash
docker build -t in-app-qps-shaper .
docker run --rm -p 8080:8080 in-app-qps-shaper
```

Tests, with Go, Node 22 and Python 3.11:

```bash
go test ./...
pip install -e ".[dev]" && pytest -q
cd web && npm ci && npm test
```

## Technical details

- **Privacy:** requests you paste are checked in your browser and are not sent to the server.
- **Shared use:** the settings live in the address of the page. Visitors do not affect each other. **Reset sample data** starts over.
- **Market model:** the invented bid chances sit in `shaping/traffic.go`. The shaping code sees only requests, bids and wins.
- **Comparison:** the bid-rate learner uses the same estimates, retests and caps. The one difference is that it does not look at the missing signal.
- **Little evidence:** below 40 sends the request check calls the worth of a request a guess. It then leans on the buyer's average.
- **Scale:** the replay has 240 requests a second and 96 segments a buyer. Finer segments would need more retests.
- **Speed:** the footer shows how long the last replay took in your browser.
- **Not included:** a live bidder, bid response checks, GPP decoding (treated as an opt-out), invalid traffic scoring beyond the clock and store checks, and user-level frequency.
