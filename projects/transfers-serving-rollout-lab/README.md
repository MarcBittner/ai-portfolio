# transfers-serving-rollout-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Java 21](https://img.shields.io/badge/Java-21-007396.svg)](https://openjdk.org/projects/jdk/21/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring%20Boot-3.3-6db33f.svg)](https://spring.io/projects/spring-boot)

A working page for the engineering manager of a blockchain-transfers data platform. One team owns the existing transfer ingestion, database and serving services and their query and API surfaces, and at the same time has to validate and roll out the next-generation streaming path. This page puts those three jobs in one place on the same synthetic dataset of 12,000 transfers over six hours across six networks:

1. **Own the portfolio.** Five services, their SLOs computed from the serving store, and the downstream consumer contracts that depend on them. Two SLO breaches sit on the legacy batch ingestion path.
2. **Validate and roll out the next generation.** Replay traffic through both paths and compare the next-generation answers with an oracle, then move live traffic in stages (shadow, 1%, 5%, 25%, 50%, 100%). Every advance is checked by named gates; a failing validation or a missing scenario blocks it with the reason, and rollback is one step.
3. **Turn goals into an executable roadmap.** A ten-item backlog with dependencies and effort is scheduled against real capacity (on-call time comes off the top), with named reasons for everything deferred and a check for a customer promise date.

**Live:** https://transfers-serving-rollout-lab-demo.tanglement.dev. All data is synthetic and held in memory; nothing real is used and nothing leaves the page.

## Try this (about three minutes)

1. **Portfolio**: on load, read the service table. `transfer-ingest` breaches both of its SLOs (coverage 89.78% against 99.9%, freshness p95 62 min against 5 min): 224 late deliveries were dropped after the hourly partition seal. `transfers-db` and `serving-api` are close enough to their limits to be marked at risk. Open the consumer contracts to see the four downstream products pinned to API contract v1.
2. **Shadow validation**: press **Clean replay**. All seven gates pass: 12,000 next-generation transfers served, exact aggregates against the oracle, p95 freshness 43 s against 62 min for legacy. Press **Late + duplicate deliveries**: legacy drops 224 late deliveries on the networks it serves and keeps 165 duplicate deliveries; the next-generation path applies all 240 late deliveries, drops 182 duplicate deliveries and still passes. Press **Stale price outage** (blocked on `price_quality` and parity: 1,159 transfers priced from a 4% stale cache) and **Upstream schema drift** (blocked on `upstream_schema` and `completeness`: 400 Ethereum events rejected by the parser).
3. **Staged rollout**: with the clean replay recorded, press **Advance to next stage** to reach Canary 1%. Press it again: refused until a passing `late_and_duplicate` validation exists. Run that validation, then advance through Canary 5%, 25%, 50% and full traffic. Press **Roll back one stage** to return to 50%. Running a blocked scenario and pressing advance is refused with the failed gate names. The rollout log records every move.
4. **Serving query API**: press **USD by network** and **Top 5 counterparties**: legacy and next-generation answers differ because legacy lost late transfers, double counted duplicate deliveries and does not serve the new network. Press **Arbitrum volume by hour**: legacy returns an error for the network it does not serve while the next-generation store answers. Every query reports row counts, the rows scanned in each store and latency.
5. **Roadmap**: plan the default quarter (4 engineers, 10 weeks, balanced): the parity harness, exactly-once ingestion and staging come first, and retiring the legacy store and the search index are deferred because their dependency chains finish past week 10. Switch the goal to **Network promise** (promise week 8): the planner refuses to claim success because the Arbitrum chain is 9 weeks and more engineers do not shorten it. Switch to **Reliability freeze** to see new capabilities deferred with a reason.

## Why it is built this way

- **The same data drives every screen.** A single deterministic generator produces the transfers, the address cluster key-value store and the asset price table; the portfolio, validation runs, query answers and oracle all read from it, so the numbers agree (the legacy store's coverage in the portfolio is the same loss the query API shows).
- **Parity is checked, not claimed.** Validation compares row counts and `(network, asset, hour)` aggregate sums from the next-generation store against an oracle built from the unique transfers with live prices. Duplicates are dropped by `(txHash, logIndex)`, late deliveries are judged against the hourly partition seal, and rejected events are counted with the first parser error.
- **Gates are real rules.** Rollout stages have explicit required scenarios; a red validation revokes that scenario's pass; advancing is refused with the failed gates or missing scenarios; rollback returns to the previous stage. The state is shared by the page and reset by **Reset demo**.
- **SQL serving store.** Both generations are loaded into an in-memory H2 database: detail tables (`raw_v1`, `raw_v2`) for top-counterparty queries and hourly rollup tables (`rollup_v1`, `rollup_v2`) upserted per transfer. Legacy drops sealed-partition late events and double counts duplicates; the next-generation path deduplicates and applies late events to the rollups. The query API runs the same SQL `GROUP BY` on both stores and compares the results.
- **Roadmap checks.** The planner schedules items non-preemptively in priority order within the effective weekly staffing (engineers less 15% on-call reserve), checks dependency order, weekly load, capacity and category balance, and returns a reason for every deferred item and a promise-date check.

## Technical details

- Java 21, Spring Boot 3.3 (web, JDBC), H2 in-memory, one static page with no build step. Container: multi-stage build, non-root user, port from `$PORT`, `GET /health`.
- `Data.java`: deterministic synthetic transfers (12,000 over six hours, six networks, eight assets), 800-address cluster key-value store, price table, scenario delivery streams (clean, late + duplicate, stale price outage, upstream schema drift).
- `Validator.java`: per-scenario replay through the legacy and next-generation paths, oracle aggregates, freshness percentiles, seven gates and the PASS/BLOCKED verdict.
- `Platform.java`: H2 schema and ingestion, hourly rollups, portfolio SLO evaluation, query API (`aggregate` by network/asset/cluster/hour, `top` counterparties) with legacy vs next-generation comparison.
- `Rollout.java`: six stages, required-scenario sets, advance/rollback refusal rules, audit log.
- `Roadmap.java`: ten-item backlog, three goals, non-preemptive week scheduler, category balance, checks and deferral reasons.
- Endpoints: `GET /health`, `GET /api/portfolio`, `POST /api/validate`, `GET /api/rollout`, `POST /api/rollout/advance`, `POST /api/rollout/rollback`, `POST /api/query`, `POST /api/roadmap/plan`, `POST /api/reset`.
- Tests: `gradle test` (JUnit 5, MockMvc) covers the dataset, every validation scenario, rollout gating and rollback, query comparison and every roadmap check. State is in memory and rebuilt on restart.
- The streaming path is modeled as an in-process replay of delivered events (partition seal, late arrival, duplicates, dead letters), not Kafka; the key-value store is an in-process map, not DynamoDB. The SQL differences (partitioned store, rollup serving tables, late-event upsert) are real SQL on H2 in PostgreSQL-compatible DDL.
