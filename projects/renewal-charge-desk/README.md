# renewal-charge-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://renewal-charge-desk-demo.tanglement.dev

![renewal run with double charges](docs/screenshot.png)

A paid online community charges its members every month. If a reply from the card processor gets lost, or two servers pick up the same job, members can be charged twice. This demo makes those faults happen on demand, shows the damage done by simple code, and shows the same run done safely. The communities, members and money are invented, and the card processor is simulated.

## Try it

1. Leave **Naive charging** and all three boxes ticked, then press **Run renewals**. After a few seconds, **members charged more than once** reads 200 and **ledger matches processor** reads No.
2. Read the list under the numbers. It follows one member through two lost replies, two charges and repeated webhooks.
3. Choose **Safe charging** and press **Run renewals** again. The same faults now give 200 charges, 0 double charges and a matching ledger.
4. Untick **Two workers run the batch** and **Webhooks arrive twice**, choose **Naive charging** and run. A lost reply alone still charges 25 members twice.
5. Press **Compare query plans**. It shows the PostgreSQL plan, pages read and time for finding who is due, without the index and with it.

## Why it is built this way

- The idempotency key comes from the run and the member, not from the attempt. A retry after a lost reply then gets the original charge back.
- A Redis lease lets a second worker skip a member cheaply. The guarantee is a unique row in PostgreSQL, so charging stays correct when Redis is down.
- The webhook event id and the ledger entry are written in one transaction. A repeated webhook changes nothing.
- A partial index covers only active subscriptions, ordered by due date, so the batch reads the rows it needs and no others.

## Technical details

- Go 1.22 with `net/http`, pgx and go-redis. One static page, no framework.
- PostgreSQL 15 and Redis 7. One Docker image starts both, or uses `DATABASE_URL` and `REDIS_URL` when set.
- 200,000 subscriptions are generated at start. Data resets on restart, and visitors share it.
- Tests run against real PostgreSQL and Redis: one charge per member under all faults, also with Redis gone; double charges in the naive run; the index reads fewer pages; the HTTP endpoints.
- The two workers are goroutines in one process that wait for each other before each member, so the overlap happens every time.
- Not included: a real payment provider, sign-in, multiple billing periods, failed-card retries, Elasticsearch, schema migrations.

```sh
docker build -t renewal-charge-desk . && docker run -p 8080:8080 renewal-charge-desk
```
