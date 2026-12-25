# Clinical order intake: lab test orders in plain words

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-order-intake-api-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00)
![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F)

A genetic testing lab takes orders from clinicians and status updates from the lab floor.
People type orders in their own words, and lab systems repeat messages or send them in the
wrong order. This app turns a typed request into a checked order and keeps the status straight.

**Live demo: [clinical-order-intake-api-demo.tanglement.ai](https://clinical-order-intake-api-demo.tanglement.ai)**

The clinicians and patients are invented.

![The order form filled from a clinician's typed request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-order-intake-api/docs/main.webp)

## Try it

1. Press **Draft the order**. The clinician, patient, date of birth, panel and sample fields fill in. Below them, the page shows who chose the panel and the text prepared for a model, with this name and date blanked.
2. Press **Send to API (201)**. You see the new order with a patient token and no name.
3. Press **Retry same Idempotency-Key (200)**. The same order comes back and nothing new is created. Then press **Send a bad order (422)** to see errors for the clinician id, birth date and sample type.
4. Press **Replay lab events** once for this order; a second press marks all five stale. Step 3 arrives first and is held. Step 1 applies, its copy is marked a duplicate, and step 2 also releases step 3. Step 4 finishes the order.
5. Press **Show log, audit chain and topic** to read the log, check the audit chain and see the status messages sent out.

## What it does

| Part | What it does |
|---|---|
| Place an order | Drafts an order from text, then sends it, retries it or breaks it |
| Lab events | Sends five status events out of order, with one repeat |
| Log, audit chain and topic | Shows the masked log, the last 8 entries of the hash chain and the outgoing status messages |
| Contract | Lists the main API routes and the rule each follows |

## How the AI is kept honest

- **The model is sent masked text.** Before a model call, code swaps common shapes of email, SSN, phone number, record number and date for tags, along with some names it has learned. This is pattern matching with gaps, so some names, dates and numbers reach the model as typed.
- **The answer must be a pair the lab accepts.** Prenatal screening on urine is thrown out, fixed rules answer instead, and the page says so. An accepted pair can still be wrong: the model can call a pregnancy request tumor monitoring, and that is kept.
- **A retry with the same key returns the first order.** This holds for a retry sent after the first answer, if the request still passes the checks and the app has not restarted. A changed order that still passes the checks returns the first one under that key. Without a key, each send makes a new order.
- **Lab events move an order one step at a time.** Sending an accepted event again, unchanged, marks it a duplicate. Event ids are shared across all orders.
- **Order responses carry a token instead of the patient.** The log is weaker and can hold a patient name.

![Lab events arriving out of order, each with its outcome](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-order-intake-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Spring Boot API]
  A --> I[Draft: rules and masking]
  I -->|masked text| G[Model gateway, optional]
  A --> O[Order service]
  O --> D[(H2 tables)]
  O --> L[Audit chain and masked log]
  O --> T[In-memory status topic]
```

## Stack

| Layer | Choice |
|---|---|
| App | Java 21, Spring Boot 3.3 |
| Data | H2 in memory through JDBC, schema in `schema.sql` |
| AI | An HTTP gateway named by `LLM_GATEWAY_URL` |
| Page | One static HTML file |
| Tests | JUnit |

## Run it

Needs JDK 21 and Gradle. The page is then at http://localhost:8080.

```bash
cd projects/clinical-order-intake-api
gradle test bootJar
java -jar build/libs/app.jar
```

Set `LLM_GATEWAY_URL` to use a model. The app posts to `/v1/chat/completions` under that address, with no API key and no model name. Without it, fixed rules choose the panel and sample.

## Technical details

- **Privacy:** there is no sign-in, and all visitors share one set of orders, one log and one audit chain. Do not type real patient details.
- **Checks on an order:** the clinician id looks like `CL-1234`, the patient name has at least 2 characters once trimmed and at most 120 as typed (an emoji can count as two), the birth date is in the past and at most 120 years ago, and the sample type fits the panel.
- **Audit:** each entry for a new order or a status change is chained to the one before with SHA-256, cut to 16 characters. It is held in memory and is not tamper proof.
- **Model calls:** if the gateway has not started to answer within 45 seconds, the call is dropped and the rules answer.
- **Tests:** seven JUnit tests cover field errors, retries, event order, masking and the audit chain.
- **Not included:** sign-in, a real queue or message topic, and certified de-identification.
