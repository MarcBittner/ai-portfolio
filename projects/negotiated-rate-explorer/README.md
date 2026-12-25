# Compare what each insurer pays for the same procedure

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://negotiated-rate-explorer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Insurers and hospitals agree on prices that differ widely, and the published files are too large to read. This app shows what each insurer pays for one procedure, by region and plan type, and which providers push the price up.

**Live demo: [negotiated-rate-explorer.demo.tanglement.ai](https://negotiated-rate-explorer.demo.tanglement.ai)**

All providers, insurers and prices are invented.

![Price range and median for each insurer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/negotiated-rate-explorer/docs/main.webp)

## Try it

1. Press the example "How much does Crestline pay for a head CT in the South?". The **Procedure** and **Region** boxes change to show how it was read.
2. Look at the chart under **Compare payers**. Each bar is the middle half of one insurer's rates and the dot is the median. The table below has the same numbers.
3. Scroll to the Crestline by provider table to see which providers cost most.
4. Press **Summarize this comparison**. A short summary appears.
5. Change **Region** or **Plan type** and watch the counts change.

## What it does

| Part | What it does |
|---|---|
| Ask a question | Turns a plain question into procedure, region, plan and payer filters |
| Compare payers | Charts and lists the 25th, median and 75th price for each insurer |
| By provider | Lists one insurer's median price at each provider, highest first |
| Put it in plain words | Summarizes the comparison in a few sentences |

## How the AI is kept honest

- **The numbers come from the query.** Code computes each median and range before any model is asked to reword them. The limit: the model writes the words around them, and a wrong sentence with right numbers gets through.
- **A summary is screened for new numbers.** Runs of plain digits in the reply are compared with the facts, and an unknown one brings back the built-in text. The limit: number words, facts rejoined with commas and digits from other scripts can pass.
- **A model's filters are checked against your question.** Region, plan and payer must match what the keyword reader finds, and so must a procedure it recognizes. The limit: when it recognizes no procedure, any listed code the model picks is accepted.
- **Placeholder prices are left out and counted.** A price under an eighth or over eight times the typical rate for that code is dropped. The limit: a real price that far off is dropped too.

![One insurer's median price at each provider](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/negotiated-rate-explorer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Go server]
  S --> A[ask: keyword reader and checks]
  S --> R[rates: columns in memory]
  S --> L[llm: number check]
  L -->|LLM_GATEWAY_URL| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | One HTML file and two copied-in script libraries, built in with `embed` |
| Data | 1.2 million generated rows held in columns, grouped by billing code |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, if you have one |

## Run it

Needs Go 1.22 or newer.

```bash
go test ./...
go run ./cmd/rateexplorer eval
go run ./cmd/rateexplorer   # then open http://localhost:8080
```

Without `LLM_GATEWAY_URL` the keyword reader and built-in text answer. `PORT` changes the port.

## Technical details

- **Data:** generated from a fixed seed at startup, over 12 billing codes, 6 insurers, 4 regions and 3 plan types. Some rows are deliberate placeholders or far off values.
- **API:** `GET /api/meta`, `GET /api/compare`, `GET /api/providers`, `POST /api/ask`, `POST /api/explain` and `GET /health`.
- **Questions:** up to 300 characters. The reader looks for known words for procedures, insurers, regions and plans.
- **Data handling:** questions go to the model when one is set up, with an id hashed from a request header or the connection address.
- **Not included:** reading real price files, a database, sign-in.
