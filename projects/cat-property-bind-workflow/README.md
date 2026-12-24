# Catastrophe Property Bind Workflow

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cat-property-bind-workflow-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-orange)
![Spring Boot 3.3.5](https://img.shields.io/badge/Spring_Boot-3.3.5-6DB33F?logo=springboot&logoColor=white)
![Temporal](https://img.shields.io/badge/Temporal-000000?logo=temporal&logoColor=white)

An insurer that sells home cover near the coast must not charge twice, sell more than a county
can hold, or keep the money when no policy comes out. This app quotes a home, binds the policy
in steps, and undoes the finished steps when a later one fails.

**Live demo: [cat-property-bind-workflow-demo.tanglement.dev](https://cat-property-bind-workflow-demo.tanglement.dev)**

The homes, prices and county limits are invented.

![A quote with its price factors above a finished bind and its steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cat-property-bind-workflow/docs/main.webp)

## Try it

1. Under **1. Quote**, press **Get quote**. The page shows $3,750 a year and each factor behind the price.
2. Under **2. Bind, and break it**, keep **Payment times out after the money is taken** and press **Bind**. The policy is bound. The history shows the payment step on attempt 2, and the home was charged once.
3. Press **Partner retries the same request**. The first result comes back with the note "duplicate key", and the number of policies stays at 1.
4. Choose **A storm is named while payment is in flight** and press **Bind**. The result is "DECLINED". The charge is refunded and the capacity is released. Charleston is now suspended, so press **Reset**.
5. Set **County** to **Galveston**, press **Get quote**, set **What goes wrong** to **Nothing**, and press **Bind** five times. The fifth is declined before a charge, because the county is full.

## What it does

| Part of the page | What it does |
|---|---|
| Quote | Prices a home from its limit, age, roof and distance to the coast |
| Bind, and break it | Runs the bind with a chosen fault and shows each step, retry and undo |
| Catastrophe exposure | Insured value held per county against its limit, and storm suspensions |

## Why it is built this way

- **A repeated request does not start a second bind.** The request key names the workflow, and a second start with that key gets the first result. Six copies sent together gave one policy. This follows the key, not the content. The same key with another quote also returns the first result, and pressing **Bind** again makes a new key and a new policy.
- **A payment timeout does not charge twice.** The charge is stored under the request key, so the second attempt finds the first charge. This works only with a payment partner that honours such keys. Here that partner is a small class in memory.
- **A failed bind is undone.** The way to undo a step is registered before the step runs, so a decline after payment refunds the money and frees the capacity. A step gets up to five attempts. If the refund itself kept failing, the workflow would stop and a person would have to finish it.
- **The storm check runs twice.** It runs first and again just before the policy is issued. A storm named between that second check and the issue step would still slip through.

![The event history of a bound policy, with a retried payment, above the capacity by county](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cat-property-bind-workflow/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Static page] -->|JSON and Idempotency-Key| A[Spring Boot API]
  A --> S[BindService]
  S -->|workflow id from the key| W[BindWorkflow on Temporal]
  W --> C[CatBook: county capacity and storm suspensions]
  W --> L[Ledger: payment and policy stand-ins]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML file |
| Service | Java 21, Spring Boot 3.3.5 |
| Workflow | Temporal Java SDK, with its in-memory test server unless `TEMPORAL_ADDRESS` is set |
| Tests | JUnit |

## Run it

Needs JDK 21 and Gradle. No database or Temporal server is needed.

```bash
cd projects/cat-property-bind-workflow
gradle test
gradle bootRun
```

Then open port 8080 on your machine.

## Technical details

- **Data:** quotes, capacity, charges and policies are held in memory and are lost on a restart. The service keeps the last 500 quotes. Visitors to the live demo share one book.
- **Prices:** the rating factors are for illustration and are not a filed rate. A home can be insured for 100,000 to 1,500,000 dollars.
- **Reset:** it clears the county book and the charges, but not the workflow history. A retry of an old request still returns its old result.
- **API:** `POST /api/binds` needs an `Idempotency-Key` header of 4 to 64 letters, digits, dashes or underscores.
- **Tests:** they cover the retried payment, the repeated request, the storm during a bind, a rejected risk and a full county.
- **Not included:** sign-in, a real payment processor, a real policy system, and a test against a separate Temporal server.
