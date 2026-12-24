# Gateway for a paid model service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://maas-token-gateway-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A company that sells access to language models has to send each request to a working server,
keep customers apart and bill the right amount. This gateway does those three jobs, and the page
lets you break things and watch.

**Live demo: [maas-token-gateway-lab.demo.tanglement.ai](https://maas-token-gateway-lab.demo.tanglement.ai)**

The model servers are simulated and the customers are invented. No model is called.

![A streamed reply with the table of servers considered](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maas-token-gateway-lab/docs/main.webp)

## Try it

1. Press **Send (streaming)**. Words arrive one by one, and a table shows each candidate server, its score, why, and which was chosen.
2. Press **Take chat-s us-west and us-east down**, then **Send 4 requests**. All four are still served, by the server in eu-north. Press **Bring them back**.
3. Press **Send the same prompt twice**. The second request reports cached prompt tokens, billed at the lower cached price.
4. Press **Send 40 at once**. The page counts how many requests were served and how many refused.
5. Press **Send 5 requests**, **Duplicate delivery on**, then **Replay last 10 events**. The page compares invoice and ledger. Press **Idempotency off (defect)** and replay again: you see a mismatch.

## What it does

| Part | What it does |
|---|---|
| Server pools | Shows each simulated server, its load and its circuit breaker |
| Stream a chat | Sends a request in either wire format and explains the routing |
| Break two regions | Takes two servers down and shows the failover |
| Prefix cache routing | Sends a shared system prompt twice |
| Burst and load shedding | Fires 40 requests and counts served and refused |
| Metering exactly once | Duplicates billing events and reconciles the invoice |
| Tenant safety | No key, another customer's usage, a forged header, a spend cap and a rate limit |

## Why it is built this way

- **On the API routes, the customer comes from the API key.** A tenant header sent by the caller does not change who is billed. The demo keys are public, so anyone can act as these customers.
- **A repeated billing event is counted once.** While idempotency is on, the ledger drops a request id it has already seen, so duplicates and replays leave the total alone. Ids are held in memory, so this lasts until a restart or reset.
- **Money is whole numbers.** Cost is kept in billionths of a dollar, with prices for uncached input, cached input and output; reasoning is billed as output. Input token counts are estimates from text length.
- **Failover happens before the first token.** The gateway tries up to three servers. A reply that stops halfway is not resumed.
- **A prepaid cap refuses new requests.** It is checked against a ledger that lags, so requests already accepted can take spending past the cap.

![A reconciliation showing a billing mismatch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maas-token-gateway-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[API caller] -->|API key| G[Go gateway]
  G --> R[Router: load and prefix cache]
  R --> E[Simulated model servers]
  G -->|usage event| Q[Delayed queue]
  Q --> L[(Ledger in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Gateway | Go, standard library only |
| Page | One embedded HTML file |
| Data | Held in memory |
| Tests | Go `testing` and a built-in eval |

## Run it

Needs Go 1.22 or later. Open http://localhost:8080 after the last command.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/maas-token-gateway-lab
go test ./...
go run ./cmd/maasgw eval
go run ./cmd/maasgw
```

## Technical details

- **Routes:** `/v1/chat/completions` and `/v1/messages`, streamed or not, plus `/v1/usage` and `/v1/models`.
- **Routing:** spare capacity and a cached system prompt raise a server's score. A server that fails three times in a row is skipped for up to 6 seconds, and then scores 30 points lower while on trial.
- **Cache:** each server remembers a short hash of the system prompt and model, so a matching hash counts as the same prompt.
- **Metering:** a request with no output is not billed. A caller who disconnects mid-reply can still be billed for part of it.
- **Privacy:** traces and usage records keep token counts, not prompt or reply text.
- **Shared state:** the page's controls under `/demo/` need no key, so any visitor can take servers down, switch off the billing check or reset.
- **Eval:** end-to-end checks of keys, streaming, billing, failover, isolation, caps and limits.
- **Not included:** real model servers or GPUs, a billing system or replication across regions.
