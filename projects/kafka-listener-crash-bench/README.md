# Kafka listener crash bench

[![Live demo](https://img.shields.io/badge/live-demo-1f4fa8)](https://kafka-listener-crash-bench-demo.tanglement.dev)
[![Projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-orange)
![Spring Boot 3.5](https://img.shields.io/badge/Spring_Boot-3.5-6db33f)
![PostgreSQL](https://img.shields.io/badge/database-PostgreSQL-336791)

An AI assistant writes a Kafka listener that works in the first test. Weeks later a customer is credited twice, or a message is missing, because a server stopped at the wrong moment.
This bench plays those moments before the code is merged. It shows, step by step, what ends wrong, and writes the review comment.

**Live demo: [kafka-listener-crash-bench-demo.tanglement.dev](https://kafka-listener-crash-bench-demo.tanglement.dev)**

All data is invented: one wallet, two payments, four answers of an assistant.

![The bench with the first answer of the assistant and the verdict "Do not merge"](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kafka-listener-crash-bench/docs/screenshot.png)

## Try it

1. Open the page. The first answer runs at once. The verdict is **Do not merge**: the account holds 5500 cents and should hold 3500, because one payment arrived twice.
2. Press **Two messages at the same time**. Two consumers read the same balance, and one payment is lost.
3. Press **Open the next answer** twice. The third answer has a transaction, a check for repeats and a wait for the broker. One row is still red: **Outgoing message not taken**.
4. Press **Repair this listener**. One line changes, all stories run again, and the verdict turns green.
5. Press **Reset sample data**, then **Copy review comment**. It is ready for a pull request.

## What it does

| Part | What it does |
| --- | --- |
| Each message once | The run without trouble. The others are compared with its end, so check it. |
| Listener, Tables, Messages | Three texts you can edit or replace with your own. **Run the stories** checks them. |
| Kafka key | Chooses the field that decides the partition. With `accountId` the two payments wait for each other. |
| Same message again | Sends a message a second time. |
| Consumer dies | Stops the listener after each step in turn, then delivers the message again. |
| Outgoing message not taken | Lets the broker fail one `send` in turn. |
| Database connection drops | Fails one statement in turn. |
| Two messages at the same time | Lets two consumers take turns, statement by statement. |
| Same message on two consumers | The same, for a consumer that lost its partition and works on. |

## How the AI is kept honest

- **A repair counts after the bench ran it.** The model's class goes through the same stories as the old one. If a story ends wrong, the page says which, and fixed rules write the repair. The limit: the stories tried here are the proof, not all that can happen.
- **Doing nothing does not pass.** On a run without trouble, the repaired listener has to leave the same rows and send the same messages as before. Empty tables may fill.
- **The page says who wrote it.** The heading reads "Repaired by a model" or "Repaired by fixed rules".
- **The reasons come from the run.** The explanations are fixed sentences, chosen by what happened in the story. No model writes them.

![The third answer, repaired with one changed line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kafka-listener-crash-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  Page[Page in the browser] -->|code, tables, messages| Api
  Api --> Bench[Bench: picks the stories]
  Bench --> Delivery[Delivery: crash, retry, order of two consumers]
  Delivery --> Interpreter[Interpreter: steps through the Java]
  Interpreter -->|SQL| PG[(PostgreSQL, one schema per check)]
  Api --> Repair
  Repair -->|asks| Model[Model, optional]
  Repair -->|else| Rules[Rules: fixed text edits]
  Repair -->|runs each repair| Bench
```

## Stack

| Layer | Choice |
| --- | --- |
| Language | Java 21 |
| Web | Spring Boot 3.5 |
| Reading the listener | JavaParser |
| Database | PostgreSQL |
| Page | HTML, CSS and JavaScript without a framework |
| Tests | JUnit, AssertJ |

## Run it

Needs Docker. The container brings its own PostgreSQL.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/kafka-listener-crash-bench
docker build -t crash-bench .
docker run --rm -p 8080:8080 crash-bench
```

Then open http://localhost:8080. For a model, set `LLM_GATEWAY_URL` to an address that answers `/v1/chat/completions`. `LLM_API_KEY` and `LLM_MODEL` are optional.

The tests need Java 21, Gradle and a PostgreSQL named in `DATABASE_URL`: `gradle test`.

## Technical details

- **No Kafka broker runs here.** Delivery, retries and lost sends are played by `Delivery.java`, so a story can be repeated exactly.
- **Java:** the class is read, not compiled. The bench knows a part of Java and Spring, listed on the page. `@Async`, a second listener or an unknown option of `@Transactional` is refused with its line.
- **Retries:** a message is tried three times, then set aside. The clock stands still.
- **Orders:** with two consumers, orders with at most two switches are tried.
- **Sent twice is allowed** when the message is the same. A new random id on each try is reported.
- **Limits:** one to four messages, 12000 characters of code, one run at a time.
- **Privacy:** the server does not store your code. With a model connected, **Repair this listener** sends the listener, tables and messages to it. The draft stays in your browser.
- **Safety:** your SQL runs as a role without rights outside its schema, one second for each statement. The schema is dropped after the check.
- **Not included:** batch listeners, Kafka transactions, JPA, timing under load.
