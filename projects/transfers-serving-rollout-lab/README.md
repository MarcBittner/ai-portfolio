# transfers-serving-rollout-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://transfers-serving-rollout-lab-demo.tanglement.dev

![a replay blocked because some transfers used an old price](docs/screenshot.png)

A team that serves records of cryptocurrency transfers is replacing its old data system. Traffic must move to the new one only when its answers are proven right, and the quarter's work has to fit the people available. This desk covers both. All transfers, prices and plans are invented.

## Try it
The rollout is shared by all visitors, so press **Reset demo** first.

1. Press **Clean replay**: every gate passes. Press **Stale price outage** or **Upstream schema drift**: the result is **BLOCKED** and the failed gates are named.
2. Press **Clean replay**, then **Advance to next stage** twice. The first moves to 1% of traffic; the second is refused until **Late + duplicate deliveries** has passed. Press that, then **Advance to next stage** again.
3. Press **Roll back one stage**, then **USD by network**. The old and new answers differ, and the page says why.
4. Press **Plan the quarter**. Set **Goal** to **Network promise** and press it again: the promised date is flagged as at risk, with the chain of work that causes it.

## Why it is built this way
- **Parity is checked, not claimed.** The new system's totals are compared with a reference built from the unique transfers at live prices.
- **Gates are real rules.** Each stage needs named replays to pass, a failed replay withdraws that pass, and rollback is always one step.
- **One generator feeds every screen,** so the portfolio, replays and queries agree with each other.
- **On-call time is taken off capacity first,** so the plan does not promise hours that are not there.

## Technical details
- Java 21, Spring Boot 3.3 with JDBC, H2 in memory, one static page with no build step.
- `Data.java` generates 12,000 transfers, `Validator.java` runs the replays and gates, `Platform.java` the query API, `Rollout.java` the stages, `Roadmap.java` the planner. Both systems' tables are queried with the same SQL.
- Tests (`gradle test`, JUnit 5 and MockMvc) cover the data, every replay, rollout refusal and rollback, queries and planner checks.
- Not included: the stream is replayed inside the process, not through Kafka; the lookup store is a map, not DynamoDB; H2 stands in for PostgreSQL.

```sh
docker build -t transfers-serving-rollout-lab . && docker run -p 8080:8080 transfers-serving-rollout-lab
```
