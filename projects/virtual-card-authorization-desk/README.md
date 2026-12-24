# Virtual card authorization: charge right, once

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://virtual-card-authorization-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A virtual card is asked to pay, and the answer has about a quarter of a second. It should not
charge twice or pass the card's limit, or turn down a good purchase. This demo breaks that
path on purpose and shows what the cardholder ends up paying.

**Live demo: [virtual-card-authorization-desk.demo.tanglement.ai](https://virtual-card-authorization-desk.demo.tanglement.ai)**

All cards, merchants and traffic are invented.

![A retried charge answered three times and charged once](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/virtual-card-authorization-desk/docs/main.webp)

## Try it

1. The page opens on **Network retries the charge**: three identical requests, one charge.
2. Untick **Protections on**. The same charge is now paid three times, and the service targets below are missed. Tick it again.
3. Press **Two charges at the same instant**. Only one fits under the monthly limit.
4. Press **Stolen card number**, then **Explain this decline to the cardholder**. The page shows a message and says whether the model or code wrote it.
5. Under the rule change section, press **Tighten merchant lock**. It is blocked, because it would decline most charges that work today.

## What it does

| Part | What it does |
|---|---|
| Failure buttons | Six prepared failures, each with its requests and the amount charged |
| Reliability | A thousand simulated authorizations against four service targets |
| Rule change check | Replays the same traffic through a proposed merchant rule |
| Every failure table | The six failures with protections on and off |
| API | A request endpoint that needs a request id, and a list of cards |

## How the AI is kept honest

- **The model does not decide a charge.** It is asked only to word a decline. The answer to the card comes from code.
- **A draft is checked before it is shown.** It is replaced by a plain template if it has an amount written like $99 that is neither the charge nor a card limit, has none of the words it looks for in a decline, or runs past 400 characters. The check is loose: other wrong statements can pass.
- **One card is decided one charge at a time.** Two charges that arrive together cannot both pass the monthly limit of one card. This holds inside one server, between resets.
- **A slow risk check has a fallback.** Once the card rules pass, a charge of 50 dollars or less is approved on them, and a larger one is declined, within the 250 ms deadline.

![A stricter merchant rule blocked before it ships](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/virtual-card-authorization-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  C[API caller] --> S
  S --> E[Authorizer: rules, request ids, per-card queue]
  S --> T[Traffic replay]
  T --> E
  S -->|on request| M[Model gateway]
  M --> V[Draft check]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node, with no web framework and no runtime dependencies |
| Page | One HTML file |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, or a template |
| Tests | Node's built-in test runner |

## Run it

Needs Node 22.18 or a later 22 release.

```bash
npm install
npm test
npm run eval     # each failure, protections on and off
npm start        # http://localhost:8080
```

## Technical details

- **Release limit:** a change is blocked if more than 0.5% of charges approved today would be declined, or if a charge refused by the merchant lock would now pass.
- **Request ids:** an id sent again with another amount on the same card is refused.
- **API:** `POST /v1/authorizations` takes an `Idempotency-Key` header. Its cards are shared by all visitors and reset when about 500 request ids are stored.
- **Limits:** state is in memory, and answer times are simulated. They show the effect of the deadline, not the speed of a server.
