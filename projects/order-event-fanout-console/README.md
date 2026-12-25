# Order event fan-out console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://order-event-fanout-console-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)](https://angular.dev/)

A shop takes an order, and three services react to it: fulfillment, search and email. When one
fails, someone has to find where the order stopped and why. This console shows that for each
order and answers a question about it, with sources.

**Live demo: [order-event-fanout-console-demo.tanglement.dev](https://order-event-fanout-console-demo.tanglement.dev)**

All orders are invented, and the AWS services are simulated.

![The order table with orders in dead-letter queues](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-event-fanout-console/docs/main.webp)

## Try it

1. Press **Reset sample data**, then click order ORD-1004 in the table. Its fulfillment queue reads dead-letter and ValidateOrder reads failed, while search and email went through.
2. Press **Ask**, with "Why did this order stop?" already filled in. You get an answer with numbered sources you can open.
3. Press **Fix the address and redrive**. The order reads Fulfilled.
4. Set **Test order** to **Payment gateway times out twice** and press **Publish order**. ChargePayment shows 2 retries, and the **Event log** shows waits of 2 and 4 seconds.
5. Choose **Carrier rejects the shipment** and publish again. RefundPayment and ReleaseStock run and the order reads Cancelled.

## What it does

| Part | What it shows |
|---|---|
| Orders and their queues | Each order, the state of its message in three queues, and the workflow result |
| Fulfillment state machine | Which states succeeded, failed, was caught, retried or did not run, and the definition file |
| Ask about an order | A short answer and the numbered sources behind it |
| Event log | What each queue, function and workflow state did, in order |

## How the AI is kept honest

- **A model answer without a real citation is thrown out.** An answer with no citation, or with a number like [9] that points at no listed source, is replaced, and so is one naming another order in the form ORD-1002. The limit: only those written forms are read, and nothing checks that the source supports the sentence.
- **Some false outcomes are caught by their words.** An answer that mentions a cancellation, refund or release that did not happen is replaced. The limit: it matches a few words, so another wording of a wrong claim can pass.
- **Without a model you still get an answer.** It is put together from the order's records, plus a runbook when one matches, and the screen says so. The live demo answered this way when these steps were last run.
- **A repeated event is not processed twice.** Each consumer records the orders it has finished and skips them. The limit: the record is in memory and is lost on restart.

![The workflow and an answer with its numbered sources](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-event-fanout-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Publish order] --> Q1[fulfillment queue] --> W[State machine]
  P --> Q2[search-index queue]
  P --> Q3[customer-email queue]
  Q1 & Q2 & Q3 -->|3 failed receives| D[Dead-letter queue]
  W --> L[Event log]
  L --> A[Assistant] --> M[Model, if set]
  R[Runbooks] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.3 REST API |
| Page | Angular |
| Queues and workflow | In process, with an Amazon States Language file |
| Search | BM25 over runbooks, in memory |
| Model | LLM_GATEWAY_URL, an OpenAI-compatible gateway that needs no key or model name (optional) |

## Run it

You need JDK 21, Gradle 8.10 and Node 22. From this folder:

```sh
gradle test
cd web && npm ci && npm run build && cd ..
```

Copy the built files from web/dist/web/browser into src/main/resources/static (create it), then:

```sh
gradle bootRun
```

Then open http://localhost:8080.

## Technical details

- **Queues.** Each of the three has its own dead-letter queue. A delivery is tried up to 3 times, 30 simulated seconds apart, and a redrive starts the count again.
- **Workflow.** The interpreter handles Task and Succeed states, with Retry and Catch rules, on a simulated clock. Nothing calls AWS.
- **Redrive.** It is offered for two faults, a missing address and an unavailable search index, and applies the fix first.
- **Data.** State is in memory, shared by visitors, and resets on restart. The console keeps the latest 40 orders.
- **Tests.** JUnit covers the queues, the workflow, the answer checks and that the test methods named in docs/SPEC.md exist.
- **Not included.** Bedrock, DynamoDB, a database, sign-in or infrastructure templates.
