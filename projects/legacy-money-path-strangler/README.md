# Replacing an old payment service without changing the bill

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://legacy-money-path-strangler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A team has to replace an old checkout service, and a slip can charge a customer twice or by the wrong amount. This app compares old and new code on sample requests, orders the move, and checks payment code for a few mistakes.

**Live demo: [legacy-money-path-strangler.demo.tanglement.ai](https://legacy-money-path-strangler.demo.tanglement.ai)**

All sample data is invented.

![Replayed requests compared between the old and new service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-money-path-strangler/docs/main.webp)

## Try it

1. Open the **1 Replay** tab. The counts show 13 requests replayed and 3 extra card charges by the old code. In the table, Q3 is 4.34 on the old side and 4.35 on the new one.
2. Open **2 Retry a payment**. Leave **Route** on **legacy only** and **Sends of the same payment** at 2, then press **Send payment**. The card shows two charges of 250.00 and a finding to refund 1.
3. Change **Route** to **new service** and press **Send payment** again. The card shows one charge.
4. Open **3 Strangler plan** and press **Write the sequencing note**. A model note or a built-in one appears, labelled with which it is.
5. Open **4 Review agent code**, keep sample A and press **Review**. The verdict is discard, with a finding for money held as a float and one for a charge without an idempotency key.

## Screens

| Screen | What it does |
|---|---|
| Replay | Runs the sample requests through both services and classes each result |
| Retry a payment | Sends one payment up to 5 times and shows the card charges |
| Strangler plan | Orders eight old endpoints, with the checks each one must pass before it ships |
| Review agent code | Parses a Go function and answers discard, patch or review, or a parse error |
| Eval | Runs the labelled cases for replay, review, plan order and the note checks |

## How the AI is kept honest

- **Code decides and the model only words the note.** Code computes classes, order and verdict. The limit: a note that passes the checks is shown as written, and the checks do not judge whether it makes sense.
- **A model note is screened for made-up numbers and ids.** A run of digits that is not in the facts, or a lone bracketed id such as [S9] that the code did not produce, gets the note replaced. The limit: other spellings slip through, such as number words, lists of ids, or a real number used wrongly.
- **A model note must name the key items.** The plan note must contain the first and last slice ids. A review note must contain each finding id and the verdict word. The limit: this is a text match, not a reading of the sentence.
- **The new service charges once per idempotency key.** A repeat returns the first result, and a payment with no key is refused. The limit: keys live in memory, and the demo starts a fresh service for each request you send.

![The gate refusing a payment function, with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-money-path-strangler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server]
  S --> R[replay: old vs new]
  S --> P[plan: ordering]
  S --> V[review: Go parser]
  S --> E[eval: labelled cases]
  S --> L[llm: note checks]
  L -->|LLM_GATEWAY_URL| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | One HTML file built into the program with `embed` |
| Code review | Go's own parser, `go/parser` |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, if you have one |

## Run it

Needs Go 1.22 or newer.

```bash
go test ./...
go run ./cmd/strangler eval
go run ./cmd/strangler serve   # then open http://localhost:8080
```

Without `LLM_GATEWAY_URL` you get the built-in notes.

## Technical details

- **Old and new:** the old code uses floating-point dollars and charges on each payment call. The new code uses whole minor units, rounds tax half-up per line and accepts USD, EUR, GBP and JPY.
- **Shadow mode:** compares the number of charges, not amounts.
- **Contract check:** a rebate row is marked for the renamed field by a fixed rule, unless another class outranks it.
- **Plan:** lowest money risk first, then busiest, and never before an endpoint it depends on. The demo has no live router.
- **Review rules:** it flags some forms of float money, of a charge with no "idem" name before it, and of a dropped charge error. The first two mean discard.
- **Review limits:** it matches common spellings only, so other forms of the same mistakes pass. An unused idempotency key parameter satisfies the second rule. A review request over 16 KB is not read yet comes back as "review", which is no approval.
- **Data handling:** pasted code is parsed, not run. The model is sent the findings and verdict, not the whole code. When a model note is accepted, the code and note stay in memory until restart.
