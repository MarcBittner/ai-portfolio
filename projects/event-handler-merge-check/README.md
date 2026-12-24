# Event Handler Merge Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://event-handler-merge-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java](https://img.shields.io/badge/Java_21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![H2](https://img.shields.io/badge/H2-1021FF)](https://h2database.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An AI assistant wrote a Kafka handler in Java. It compiles, it reads well, and it works on the first try.
This bench runs it through crashes, failed calls and two consumers at once, shows step by step where the data goes
wrong, and offers a repair only after running that repair the same way.

**Live demo: [event-handler-merge-check-demo.tanglement.dev](https://event-handler-merge-check-demo.tanglement.dev)**

The shop, its stock and its orders are invented.

![The trials: the verdict, seven kinds of trouble with their wrong ends, and the handler beside them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-handler-merge-check/docs/screenshot.png)

## Try it

1. **Trials** says **Do not merge**: 41 of 92 trials end wrong. Press **Replay a failure**. The process dies after line 43, Kafka delivers order O-1 again, and the stock falls from 10 to 4 where 7 is right.
2. Press **Show the next repair**. One added line, `@Transactional` on the listener, ends the crash failures. The table shows what stays broken. Press **Take this repair**.
3. Do the same three more times: a swallowed exception, a missing row lock, a message sent outside the transaction. The verdict turns to **No wrong end** in 134 trials.
4. In the text on the right, delete `FOR UPDATE` in line 37 and press **Check this handler**. **Two events at the same moment** turns red again. Its **Replay** shows both consumers reading the same stock.
5. Paste a handler of your own with its tables and events. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Trials | The verdict, the wrong ends for each kind of trouble, and the three texts to edit |
| Replay | One trial step by step: which consumer, which line, what was saved |
| Next repair | The changed lines, and the wrong ends before and after |

## How the AI is kept honest

- **The code is run, not judged by reading.** A trial ends wrong when the tables or the messages differ from a run without trouble. The bench knows only the events you give it, and it lists the lines they did not reach.
- **A repair must pass the same bench.** It has to do the same job, settle at least one kind of trouble and break none that worked. The bench cannot tell whether the business rule itself is right.
- **The model writes, the bench decides.** If a language model is connected, it drafts the next repair. When its draft fails the bench, or no model answers, a fixed list of six repairs steps in, and the page says so. The list covers common faults only.
- **Pasted code is not compiled or loaded.** An interpreter reads it and knows a fixed set of calls. What it does not know is refused with the line number, so some good handlers are refused too.

![The replay: the process dies between two statements, and the second delivery takes the stock again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-handler-merge-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page, texts kept in the browser] -->|handler, tables, events| A[Spring Boot]
  A --> S[Java parser and interpreter]
  S --> T[Trials: crash, failure, two consumers]
  T <--> H[(H2 in memory, new for each trial)]
  T --> C[Compare with a run without trouble] --> P
  P -->|next repair| W[Workshop]
  W -->|if connected| L[Language model]
  L --> J[Judge: same trials]
  W -->|if not| F[Fixed list] --> J
  J --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.3 |
| Reading Java | The parser of the JDK, an interpreter of its own |
| Data | H2 in memory, one database for each trial |
| Page | TypeScript, React 18, Vite |
| Model | Any chat completions address, or none |
| Tests | JUnit and Vitest |

## Run it

Needs Docker. The tests need a JDK 21, Gradle and Node 22. The model settings are optional.

```bash
cd projects/event-handler-merge-check
docker build -t event-handler-merge-check .
docker run --rm -m 256m -p 8080:8080 \
  -e LLM_GATEWAY_URL=... -e LLM_GATEWAY_KEY=... -e LLM_MODEL=... event-handler-merge-check

gradle test
cd web && npm ci && npm test
```

## Technical details

- **Two consumers:** both run on real threads, and the bench decides who takes the next step. A pauses after each of its steps in turn, B does some, then A goes on. Up to 420 trials for one check, and the page says when some were left out.
- **Transactions:** `@Transactional` counts only when the call passes the Spring proxy. A checked exception commits. A failed statement is tried both ways: the whole transaction is lost, or it goes on.
- **Locks:** a row lock makes the second consumer wait. When each waits for the other, one loses and is delivered again.
- **Messages:** a second copy of a message is a note, not a fault, because Kafka delivers at least once. Rows in a table named `outbox` count as sent.
- **It reads:** `JdbcTemplate`, `KafkaTemplate`, `TransactionTemplate`, `Acknowledgment`, records, strings, lists, `BigDecimal`. It does not read JPA, loops with `while`, or batch listeners.
- **Sizes:** 20,000 characters of Java, three events.
- **Privacy:** the server keeps no copy. A connected model receives the pasted code. 120 model calls an hour for all visitors.
- **Not included:** a real Kafka broker, the locking of your own database, load, sign-in.
