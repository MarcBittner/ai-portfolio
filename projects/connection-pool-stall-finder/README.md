# Connection Pool Stall Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://connection-pool-stall-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-437291?logo=openjdk&logoColor=white)
![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)

A Java service stops answering while its database has nothing to do: every connection in the pool
is taken by a request that waits for something else. This page causes that outage for real, reads
the thread dump to name the line of code, and runs each fix under the same load.

**Live demo: [connection-pool-stall-finder-demo.tanglement.dev](https://connection-pool-stall-finder-demo.tanglement.dev)**

The order service, its orders and the credit service are invented. The timings are measured.

![A stalled run: four orders hold the connections, the others wait and fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/connection-pool-stall-finder/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 20 orders arrive at a pool of 4 connections. 8 are answered and 12 fail. The thread dump names `CreditClient.check`, an HTTP call inside the transaction.
2. Press **Run all four**. The bigger pool holds. So does the last version. **Check before the transaction** is fast, but it approves one order that a colleague had raised above the credit limit meanwhile.
3. Press **Twice the load**. The bigger pool now fails 14 of 40 orders. **Check before it, then compare the version** still answers all 40, from 4 connections.
4. Press **The audit row has its own transaction**, then **Run all four**. Here each order holds one connection and waits for a second. **Write it in the same transaction** loses three audit rows.
5. Press **As it is now** in the table, then **Use the dump of the run above** and **Find the holders**. Or paste a dump of your own service. Under **Your own numbers** you change the load.

## What it does

| Part | What it does |
|---|---|
| Timeline | When each request waited for a connection and when it held one |
| Finding | What the holders wait for, the line of code, the transaction around it |
| Which fix holds? | Four versions of the service under the same load, with failures and wrong results |
| Your own numbers | Requests, pool size, wait limit and speed of the credit check |
| Read your own thread dump | The same reading for a dump from `jcmd` or `jstack` |

## Why it is built this way

- **It counts wrong results next to failures.** Moving the remote call out of the transaction ends the stall and opens a gap in which the order can change. So one order is changed during its check, and the run looks at what was approved. It plays this one edit, not other races.
- **The stall is measured, not drawn.** A run starts Spring transactions, a HikariCP pool and a database of its own, and calls a credit service over HTTP. The limit: the database is H2, and all parts share one Java process.
- **The dump reader looks at who holds, not at who waits.** Most threads in such a dump show the same waiting line. The reader finds the few that are in a transaction or run SQL. One dump is one moment, so a leaked connection has no thread to name.
- **A bigger pool gets a fair test.** Its size is worked out for the first load, including the other pages. With the sample numbers it passes there and fails at twice the load.

![Each order holds one connection and waits for a second one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/connection-pool-stall-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Angular page] --> A[Spring Boot REST API]
  A --> L[Load run: request threads]
  L --> S[Order service, one of its versions]
  S --> H[HikariCP pool] --> D[(H2 in Oracle mode)]
  S -->|HTTP| C[Slow credit service]
  L -->|thread dump| R[Dump reader]
  A -->|pasted dump| R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot, Spring transactions, HikariCP |
| Data | H2 in memory, in Oracle mode |
| Page | TypeScript, Angular |
| Tests | JUnit, Cucumber |

## Run it

Needs Docker. The Java tests run while the image is built.

```bash
docker build -t connection-pool-stall-finder .
docker run -p 8080:8080 connection-pool-stall-finder
```

Then open http://localhost:8080.

## Technical details

- **On paper:** a request can wait for its turn while the turns before it take less than the wait limit. With a check of 600 ms and a limit of 1,000 ms, two turns fit, so 4 connections answer 8 orders.
- **Second connection:** when each request holds one and asks for another, the pool needs one more connection than there are requests. Below that they can wait for each other until the limit. Chance decides who gets through, so that count changes between runs.
- **Reading a dump:** it knows HikariCP, Tomcat JDBC, DBCP2, C3P0 and Oracle UCP, Spring and Jakarta transactions, and common HTTP clients and database drivers.
- **What a dump cannot show:** virtual threads are missing from `jcmd` and `jstack` text. The reader cannot tell two pools apart, and takes a late first connection for a second one.
- **Two visitors at once:** two runs work at a time. Up to 12 others wait, at most 20 seconds, and are then asked to try again.
- **Limits:** 40 requests, 45 connections, dumps of 2 MB.
- **Privacy:** the server stores nothing. A pasted dump is read once.
- **Not included:** a real Oracle database, an agent that takes dumps from other machines, and sign-in.
