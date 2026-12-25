# Catalog record feed desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://catalog-record-feed-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)
![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A library's catalog search gets its records from a separate cataloging system. That system
changed two fields in a new release, so many new and corrected records stopped reaching
readers. This desk shows the search engineer what broke and lets them replay the held
messages.

**Live demo: [catalog-record-feed-desk-demo.tanglement.dev](https://catalog-record-feed-desk-demo.tanglement.dev)**

All records are invented.

![Parked messages grouped by cause, above the search results readers see](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/catalog-record-feed-desk/docs/main.webp)

## Try it

1. Press **Reset demo**. Type "flood marks" in **Search the catalog** and press **Search**. It finds 0 records.
2. Under parked messages, press **Show message** to see the new record shape, then **Save as contract check** on the first row. The contract checks show it as "Fail".
3. Tick **Read the year from** `dateIssued` and **Read each subject from its** `term`, then press **Preview replay**. It says 9 would be indexed, 1 skipped as older and 1 still parked.
4. Press **Apply and replay**, then **Search** again. The flood marks record is there and the check says "Pass".
5. Press **Write incident review** to read what happened and what is still open.

The demo is shared, so another visitor can change it while you look.

## What it does

| Part | What it does |
|---|---|
| What readers see | Full-text search over title, contributor and subjects |
| Parked messages | Groups held messages by cause, with a sample of each |
| Fix and replay | Two reading rules, a preview and a replay |
| Contract checks | Saved messages, shown as Pass or Fail under the current rules |
| Incident review | Timeline, counts, open items and actions |

The page also links to the OpenAPI reference. The upstream system posts to
`/api/v1/record-events`.

## Why it is built this way

- **A message with a missing field is parked with its reason.** It is stored for replay once the cause is fixed. The limit: some input is refused and not stored, such as broken JSON, a message over 4,000 characters, or any message once the log is full.
- **An older revision does not overwrite a newer one.** The database update applies only when the incoming revision is higher. The limit: it trusts the revision number the sender gives.
- **A record with an empty title stays parked.** Neither reading rule supplies one, so it is listed as open, for the cataloging team. The limit: a wrong value in the right shape passes.
- **A message can be kept as a test.** A saved contract check is read again with the rules that are on. The limit: it may not be the message on that row, and a failing check blocks nothing.
- **A preview does not write.** It runs the same pass without saving. The limit: messages that arrive before you apply change the numbers.

![The preview of a replay with its counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/catalog-record-feed-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Cataloging system] --> A[Spring Boot API]
  P[Angular page] --> A
  A --> C[Record contract and reading rules]
  A --> D[(PostgreSQL)]
  D --> S[Full-text search]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Angular |
| API | Java 21, Spring Boot |
| Database | PostgreSQL through Spring `JdbcClient` |
| Tests | JUnit |

## Run it

Needs JDK 21, Maven, Node 22 and an empty PostgreSQL database. Put its address, with a user
name, in `DATABASE_URL`. Then open port 8080.

```bash
cd projects/catalog-record-feed-desk/web
npm ci
npm run build
cd ..
export DATABASE_URL=postgres://user:password@localhost:5432/catalog
mvn package
java -jar target/app.jar --spring.web.resources.static-locations=file:web/dist/web/browser/
```

`mvn package` runs the tests, which reset that database.

## Technical details

- **Review text:** the counts and open items come from stored messages. The account of what happened is fixed text, and no model writes it.
- **Rules:** two fixed switches, not a rule editor. Unticking one does not turn it off.
- **Limits:** the message log takes 300 entries, counting the sample ones.
- **Docker:** the image starts its own PostgreSQL, or uses `DATABASE_URL` when set.
- **Tests:** JUnit against a real PostgreSQL covers the rules, preview, replay and parking.
- **Accessibility:** labelled controls, focus styles and an announced search count. No audit has been done.
- **Not included:** sign-in, a message queue, a separate search engine and schema migrations.
