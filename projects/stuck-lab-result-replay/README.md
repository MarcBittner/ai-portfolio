# Lab results stopped reaching the care team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stuck-lab-result-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Angular 22](https://img.shields.io/badge/Angular-22-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
[![Apache Kafka 4.1](https://img.shields.io/badge/Apache_Kafka-4.1-231F20?logo=apachekafka&logoColor=white)](https://kafka.apache.org/)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

Lab results pass through a queue on their way to the care team, and sometimes stop. This page
shows where and why, repairs it, and counts that none was lost or stored twice.

**Live demo: [stuck-lab-result-replay-demo.tanglement.dev](https://stuck-lab-result-replay-demo.tanglement.dev)**

All members and lab results are made up.

![The incident: one partition stuck, its lag line climbing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-lab-result-replay/docs/screenshot.png)

## Try it

1. Open the page. It reads **Stuck: partition 2 has not moved since** a time, with a count of results waiting. A partition is one of three lanes of the queue. One line in the graph climbs.
2. Press **Set this record aside and replay**. The line falls to zero. **The count** shows sent = stored + set aside, and 0 stored twice.
3. Under **Fault**, choose "The consumer dies after storing, before committing" and press **Break it**. After the verdict, press **Restart the consumer and replay**. The count shows messages delivered a second time and recognized.
4. Choose "The database stops taking writes: a report holds a lock", press **Break it**, then **End the blocking session and replay**.
5. Press **Reset sample data** to return to the first incident.

## What it does

| Part of the page | What it does |
|---|---|
| Verdict | Where the queue stopped, since when, how many wait, one repair |
| Graph | Lag per partition: end offset minus committed offset, from the broker |
| The record it is stuck on | The FHIR Observation and the failing field |
| How the cause was found | A field=value search over this incident's log lines. No log tool runs here |
| The count, Set aside | Proof after the repair, and what waits for a person |
| Runbook from this incident | Symptom, check, repair, proof |

## Why it is built this way

- **Exactly once in effect.** The consumer writes the message id and the result in one database transaction, then commits the Kafka offset. A kill in between means redelivery, and the id is recognized.
- **The kill is real.** The consumer is its own process, ended with SIGKILL between write and commit.
- **Order per member holds.** Later records for a broken record's member wait behind it, so a correction cannot arrive first.
- **Old content never replaces new.** The guard compares `meta.lastUpdated`. FHIR says version ids have no order.
- **The cause is read, not assumed.** It comes from group offsets, the log and PostgreSQL's lock report, not from the chosen fault.

![The count after the repair and the records set aside](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-lab-result-replay/docs/detail.png)

## Who runs it this way

- [Confluent: monitor consumer lag](https://docs.confluent.io/platform/current/monitor/monitor-consumer-lag.html) defines lag as the offsets a consumer is behind and says to watch it.
- [Idempotent consumer pattern](https://microservices.io/patterns/communication-style/idempotent-consumer.html) records processed message ids in the database and discards repeats.
- [FHIR R4 Resource](https://hl7.org/fhir/R4/resource.html) says clients cannot assume a later version id means a later version, and that `lastUpdated` can be used to judge currency.

## Architecture

```mermaid
flowchart LR
  P[Angular page] -->|GraphQL| A[Java API]
  A -->|made-up results| K[(Kafka, KRaft, 3 partitions)]
  K --> C[Consumer process]
  C -->|id + result, one transaction| D[(PostgreSQL)]
  C -->|JSON log lines| A
  A -->|offsets, group members| K
  A -->|lock report, count| D
```

## Stack

| Layer | Choice |
|---|---|
| Page | Angular 22, TypeScript, a hand-drawn SVG graph |
| API | Java 21, graphql-java, JDK HTTP server |
| Queue | Apache Kafka 4.1 native broker, official Java client |
| Data | PostgreSQL 17 through JDBC |
| Tests | JUnit on a real broker and database, Vitest through the Angular runner |
| Container | One image on a slim Debian base (`python:3.11-slim`) |

## Run it

Needs Docker.

```bash
cd projects/stuck-lab-result-replay
docker build -t stuck-lab-result-replay .
docker run --rm -p 8080:8080 stuck-lab-result-replay
```

Then open http://localhost:8080. CI's tests, from the repository root, need JDK 21, Gradle 8 and Node 22: `scripts/ci/run-project.sh stuck-lab-result-replay`.

## Technical details

- **Privacy:** no sign-in, no typed text. Each visitor's topic and rows are removed after three idle minutes.
- **Limits:** three incidents at once, one of them prepared for the next visitor. A further visitor is told to wait. The made-up lab stops after about 3,000 messages per incident.
- **Memory:** `docker stats` on x86-64 showed about 230 MB with one incident, 365 MB with three. Not built on ARM.
- **Data:** made up. The LOINC test codes were not checked against loinc.org.
- **Tests:** a real kill between store and commit, two full replays, a late older record, and each fault through to its count.
- **Assumptions:** resends keep their message id, a member stays on one partition, and `lastUpdated` changes with content.
- **Left out:** releasing set-aside records, full FHIR validation, a dead-letter topic, cloud deployment.
- **Main choice:** ids in the database transaction. Not taken: Kafka transactions, which do not cover a write to this database.
- **At ten times the size:** more partitions and consumer instances, and a count by offset ranges instead of reading the whole topic.
- **Where data is held and duties:** in the container. Real US lab results are protected health information. [45 CFR 164.306](https://www.law.cornell.edu/cfr/text/45/164.306) requires protecting its confidentiality, integrity and availability, including records set aside.
