# Provider event orchestrator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://provider-event-orchestrator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin](https://img.shields.io/badge/Kotlin-1.9-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)

A company that pays people through outside payroll, benefits and bank providers gets a messy
stream of events back. This demo turns that stream into something to check against its own
ledger, lists what does not match, and lets a model suggest a fix for a person to approve.

**Live demo: [provider-event-orchestrator.demo.tanglement.ai](https://provider-event-orchestrator.demo.tanglement.ai)**

All providers, amounts and people are invented.

![Mismatches against the ledger with a proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-event-orchestrator/docs/main.webp)

## Try it

1. Press **Plan it** on the filled-in hire request. You get the reading of the sentence and the provider steps. **Contractor in Germany** adds a human review, and **City we do not cover** is declined with no steps.
2. Press **Replay and reconcile**. The log shows a repeat ignored, an early event held, a bank call failing three times and a memo treated as text.
3. Six ledger mismatches appear. Press **Wrong draft** on the first: the checks reject it, show why, and a replacement from fixed rules takes its place.
4. Press **Approve** or **Decline**. The **Audit trail** adds a chained entry.
5. Press **Show eval table** to run the five check suites without a model.

## What it does

| Part | What it shows |
|---|---|
| Plan a hire | A sentence read into country, worker type, date and pay, then steps with their gates |
| Replay a day of provider traffic | What happened to each call and event |
| Mismatches against the ledger | Expected and actual amounts, a proposed action and its check |
| Audit trail | Each decision, linked to the one before by a hash |
| Checks that run without a model | A table of five suites and what passed |

## How the AI is kept honest

- **A model reading of the request must agree with fixed rules.** Country, worker type, start date and pay are compared. The limit: the currency is not compared.
- **A model's proposed action has to pass code checks.** A ledger edit must be within 1% of the expected amount, and a currency mismatch allows no ledger edit. The limit: an allowed action can still be the wrong choice.
- **Approving moves no money.** It records your decision in the audit trail. The limit: the trail is in memory and is lost on restart.
- **A provider's memo is not put in the model's prompt.** The fix request is built from the mismatch's kind, provider, ids, amounts, currencies and a note written by the code. The limit: the memo warning matches only a few phrases.

![A hire plan and the replay log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-event-orchestrator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  H[Hire request] --> P[Planner] -->|optional| M[LLM gateway]
  P --> S[Provider steps]
  E[Scripted calls and events] --> I[Ingest] --> R[Reconcile] --> F[Proposals]
  F -->|optional| M
  F --> A[Person decides] --> T[Audit chain]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Kotlin 1.9 on JDK 21 |
| Server | Spring Boot 3.3 |
| Page | One HTML file with an inline script |
| Build and tests | Gradle |
| State | In memory, one session shared by visitors |

## Run it

You need JDK 21 and Gradle 8.10. From this folder:

```sh
gradle test
gradle bootRun
```

Then open http://localhost:8080. Set LLM_GATEWAY_URL to an OpenAI-compatible gateway that needs no key or model name to use a model; without it the fixed rules answer.

## Technical details

- **Ingest.** Events are deduplicated by id and applied in sequence per record, with early ones held.
- **Failed calls.** Up to three attempts with waits of 1, 2 and 4 seconds on a simulated clock. After three failures in a row the provider's circuit opens for 30 seconds.
- **Model answers.** The page shows the tier and label that the gateway returns. A gateway that answers 429 is tried up to three times.
- **Mismatch kinds.** Amount, duplicate charge, missing settlement, wrong currency and a settlement with no ledger line.
- **Tests.** The five suites and unit cases. They guard against regressions and do not measure the model.
- **Not included.** Real provider connections, sign in or a database.
