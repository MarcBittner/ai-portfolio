# Catalog record feed desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg?branch=main)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://catalog-record-feed-desk-demo.tanglement.dev

![The desk after the upstream release: parked messages, the search results readers see, and the causes](docs/screenshot.png)

A library's catalog search gets its records from a separate cataloging system. That system released a new version and changed two fields, so new and corrected records stopped reaching readers. This desk shows the engineer who owns search what broke, lets them fix it and replay the held messages, and writes the incident review. All records are invented.

## Try it

1. Press **Reset demo**. Type `flood marks` in **Search the catalog** and press **Search**. It finds 0 records.
2. In **2. Parked messages, grouped by cause**, press **Show message** to see the new record shape, then **Save as contract check** on the first row. Section 4 shows that check as **Fail**.
3. In **3. Fix and replay**, tick **Read the year from dateIssued** and **Read each subject from its term**, then press **Preview replay**. It says 9 would be indexed, 1 skipped as older and 1 still parked. Nothing changes yet.
4. Press **Apply and replay**, then press **Search** again. The flood marks record is there and the check now says **Pass**.
5. Press **Write incident review** to read what happened, what is still open and what should change.

## Why it is built this way

- A message that breaks the contract is parked with its reason, never dropped, so it can be replayed once the cause is fixed.
- A revision only replaces an older one. Replaying a held message can not undo a later correction.
- A record that is wrong at the source (here, one with no title) stays parked. It goes back to the cataloging team instead of being patched in search.
- A real failing message can be saved as a contract check, so the incident leaves a test behind.

## Technical details

- Java 21 and Spring Boot 4: a versioned REST API under `/api/v1`, with the OpenAPI reference at `/swagger-ui.html`. The upstream system's entry point is `POST /api/v1/record-events`.
- PostgreSQL 16 through Spring `JdbcClient`, with its full-text search.
- Angular 20 front end with labelled controls, keyboard focus styles and announced results. It has not had an accessibility audit.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: JUnit against a real PostgreSQL, run in CI.
- The reading rules are two fixed switches, not a rule editor. The incident review is assembled from the stored messages, not written by a model.
- Not included: sign-in, a message queue, Elasticsearch, schema migrations.

```sh
docker build -t catalog-record-feed-desk . && docker run -p 8080:8080 catalog-record-feed-desk
```
