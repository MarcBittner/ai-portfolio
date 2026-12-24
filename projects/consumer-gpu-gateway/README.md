# Consumer GPU Gateway

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://consumer-gpu-gateway-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Rust](https://img.shields.io/badge/Rust-B7410E?logo=rust&logoColor=white)](https://www.rust-lang.org/)
![Pingora](https://img.shields.io/badge/Pingora-proxy-F6821F)
[![Tokio](https://img.shields.io/badge/Tokio-async-463E3B)](https://tokio.rs/)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-425CC7?logo=opentelemetry&logoColor=white)](https://opentelemetry.io/)

Imagine selling access to AI models that run on graphics cards in people's homes. Any of them
can be unplugged, lose power halfway through an answer, or be busy with a game. This gateway
sits in front of them. Callers use one address, and a request that gets no answer moves to
another machine. A reply can still break off, and is then billed up to the last word that arrived.

**Live demo: [consumer-gpu-gateway-demo.tanglement.dev](https://consumer-gpu-gateway-demo.tanglement.dev)**

The machines are simulated, and the customers and prices are invented. No AI model runs here.

![Two failing machines taken out and two spares added, with the event list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consumer-gpu-gateway/docs/main.webp)

## Try it

1. Press **Reset fleet**, then **Stream reply**. The reply arrives word by word, and the line below it names the machine that served it, on attempt 1.
2. In the **Fleet** table set **attic-4090** to **unplugs it** and press **Stream reply** again. The reply still arrives, now from another machine on attempt 2.
3. Set **den-3090** to **power cut mid-reply** and press **Send 40 requests**. A few are cut off. The event list says after how many tokens, and that only those are billed.
4. Press **Run fleet tick**. The failing machines are evicted, and spare ones are added so that five keep serving.
5. Press **Queue batch of 60**. The count climbs to 60, and the billing ledger shows those rows as batch work at half price.

## What it does

| Part | What it does |
|---|---|
| Send one request | A streamed reply, with the machine, the attempt and the tokens billed |
| Load and control loop | A burst of 40 requests, a batch of 60, and the tick that evicts and adds machines |
| Fleet | Seven machines with memory in use, speed, success rate and value for money, and a way to break each one |
| Billing ledger | The latest requests with customer, attempts, tokens and cost |

## Why it is built this way

- **A request moves only before its first token.** After that, a second try would repeat words the caller already has. The stream ends, and the bill stops at the last token that arrived.
- **Full machines are never overfilled.** The gateway reserves memory on a machine before it sends a request. When all are full, the caller is told to try again shortly. Batch work waits up to 30 seconds instead.
- **Routing goes by what it sees.** It scores recent failures, requests in progress, free memory, price and speed. Speed is the card's rated speed until the measured speed drops below 60% of it. The setting you use to break a machine is not part of the score.
- **The bill and the trace are one record.** Each model request with a readable body writes one OpenTelemetry span, and the ledger is read back from those spans. A body that is not JSON is refused and leaves no span.
- **A machine can come back.** **Run fleet tick** evicts one that fails too often or gives too little for its price. After three more ticks it returns as a spare. There is no timer, so nothing is evicted until someone presses it.

![A reply that moved to a second machine, was cut off, and was billed only for what arrived](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consumer-gpu-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Caller] --> G[Pingora proxy]
  G --> S{Pick and reserve a machine}
  S --> N1[Simulated machine]
  S -->|no answer or full| N2[Another machine]
  N1 & N2 -->|tokens| G
  G --> T[OpenTelemetry spans] --> L[Billing ledger]
  K[Fleet tick] -->|evict, add, drain| S
```

## Stack

| Layer | Choice |
|---|---|
| Proxy | Rust, Pingora |
| Background work | Tokio |
| Simulated machines | Axum, one small HTTP server for each |
| Records | OpenTelemetry spans kept in memory |
| Page | One HTML file with its script inline |

## Run it

Needs Rust, cmake and a C++ compiler. Run from this folder.

```bash
cargo test --release
cargo run --release   # http://localhost:8080
```

## Technical details

- **API:** `POST /v1/chat/completions` streams, and `POST /v1/embeddings` answers at once. `x-customer` names who pays, and `x-priority: batch` asks for the cheaper, slower tier.
- **Refusals:** 429 with `retry-after` when every machine is full, 503 when none can serve the model, 404 for an unknown model.
- **Simulation:** each machine streams fixed text at its card's rated speed. One word counts as one token.
- **Eviction:** more than 30% of recent attempts failed, or less than 40% of the fleet's middle value for money.
- **Privacy:** prompts are not stored. The ledger keeps the customer name, model, machines tried, token counts and cost.
- **Prices:** a customer pays for the words in the prompt and the words delivered. A refused request costs nothing.
- **Data:** in memory and shared by all visitors. A restart clears it, and the ledger empties itself after 2000 requests.
- **Tests:** unit tests for routing, eviction and prices, and tests that start the gateway and break machines under it.
- **Not included:** real GPUs or models, API keys, secure links to the machines, export of spans, and more than one gateway.
