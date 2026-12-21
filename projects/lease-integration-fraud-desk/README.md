# lease-integration-fraud-desk

A leasing platform lives or dies on the feeds from property-management systems: each vendor sends applications in its own shape, retries events, and sometimes renames a field without telling anyone. This desk shows the layer that copes with that, and the review queue and delivery view built on top of it.

Live: https://lease-integration-fraud-desk-demo.tanglement.ai (fictional applicants, properties and feeds)

## Try it (about 3 minutes)

1. Press **Send all 8**. Eight deliveries from three feeds land: JSON webhooks, a nested envelope with annual income, and a one-line pipe-delimited export. All become one normalised record.
2. Read the **fraud review queue**. One pay stub's net pay does not equal gross minus deductions and an image editor saved it; another file was already submitted by a different applicant through a different feed; one applicant claims far more income than their only stub shows.
3. Look at **dead letters**: a vendor renamed `Person.Mail`. The payload is kept whole with the reason, and nothing guessed its way into the database.
4. Press **Send** on delivery 1 again, a webhook retry. It is counted as a duplicate and changes nothing.
5. Press **Reviewer note** on a flagged row. A model writes two sentences from the evidence; if it adds a number or makes a decision the note is replaced by a fixed template, and the page says which one you got.
6. Open the **feed health** table, then drag the events-per-second slider in the **Kubernetes panel** past the maximum the autoscaler allows.

## Why it is built this way

- **Idempotent by construction.** The unique key on `(source, external_id)` makes redelivery harmless, so the sender can retry freely.
- **Bad input is data.** A payload that does not match a feed's shape goes to a dead-letter table with the raw body and the missing path, so a vendor change shows up as a count to chase, not a silent loss.
- **Code decides.** Fraud flags come from rules with the evidence attached, and cross-applicant reuse is a SQL query. The model only writes the note, and its note is checked.
- **The platform is checked too.** The manifest is parsed and tested for probes, zero-downtime rollout, a disruption budget that can be met, no database credential in the file, and a connection budget that the maximum pod count cannot exceed.

## Technical details

TypeScript on Node 22, `node:http`, no framework. PostgreSQL 16 through `pg`; the live demo runs a small Postgres in the same container and each test run gets its own schema. The schema in `sql/schema.sql` is plain PostgreSQL.

```
DATABASE_URL=postgres://postgres@127.0.0.1:5432/postgres npm test   # build + node:test, needs a PostgreSQL
npm run build && npm start   # http://localhost:8080
```

| File | Role |
|---|---|
| `src/feeds.ts` | three feed parsers into one `Canonical` shape; raise `FeedError` on drift |
| `src/db.ts` | transactional idempotent intake, dead letters, feed health queries |
| `src/fraud.ts` | document rules and scoring |
| `src/note.ts` | model note and its validator |
| `src/platform.ts` | manifest checks and autoscaler capacity |
| `k8s/platform.yaml` | Deployment, Service, HorizontalPodAutoscaler, PodDisruptionBudget |

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable the model. Limits: the throughput per pod (40 events a second) is an assumption, not a measurement; document metadata is supplied by the feed rather than extracted from files; rules and samples were written together, so they are a regression gate, not an accuracy measure. The demo database is not persistent and resets on restart.
