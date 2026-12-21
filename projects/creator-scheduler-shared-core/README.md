# One shared core for sign-in, permissions, billing and notifications

A small scheduling tool for creators, built to show one idea: the web screen and the phone screen should not each decide who may do what. Both call one GraphQL API, and every request passes through the same sign-in check, role check, plan check, background publishing job and notification rules.

**Live demo:** https://creator-scheduler-shared-core.demo.tanglement.ai (all data is made up and the social channels are simulated)

![The demo after the guided path](docs/screenshot.png)

## Try it (about three minutes)

1. Press the six guided steps in order, or pick a person yourself and use the forms.
2. **A viewer cannot schedule.** Cleo, on the phone client, is refused with `ROLE_TOO_LOW`. The audit log records `mobile`.
3. **Someone outside the workspace sees nothing.** Dev belongs to another workspace and gets `NOT_MEMBER`.
4. **The free plan has limits.** Ben schedules three posts; the fourth is `PLAN_LIMIT`, and tiktok is `CHANNEL_NOT_ON_PLAN`.
5. **A signed billing event upgrades the plan, once.** The same event sent again is ignored, and so is an older one that arrives late.
6. **A lost channel reply publishes once.** The channel accepted the post but the answer never came back; the retry reuses the idempotency key.
7. **A crashed worker is recovered, a dead channel notifies once.** The lease expires and the post goes out. A channel that stays down is retried with growing delays, then the author and the owner each get one failure notice. Cleo has muted email, so she only gets the in-app copy.

Use **Expired token** and **Tampered token** to see sign-in refuse a bad session.

## What each rule does

| Rule | Where it is decided |
|---|---|
| Who are you | Signed session token with an expiry; a bad or missing one is `UNAUTHENTICATED` |
| Which workspace | Membership row; another workspace's data is `NOT_MEMBER` |
| What may you do | Role per action: viewer reads, editor schedules and cancels, owner manages billing |
| What does the plan allow | Scheduled-post limit and channel list per plan, checked on every schedule |
| Payment provider events | HMAC signature, event id recorded once, stale events ignored |
| Publishing | Jobs claimed with a lease that expires if the worker dies, backoff of 2, 4, 8 minutes, four tries |
| Notifications | One per person, kind and key, with per-person mutes; failures also reach workspace owners |

## Run it

Needs Node 22.18 or later.

```bash
cd projects/creator-scheduler-shared-core
npm install
npm start        # http://localhost:8080
npm test
```

## Technical details

**Stack:** TypeScript on Node 22 (type stripping, no build step), GraphQL (`graphql-js` schema and resolvers), a Postgres-dialect database held in memory by [pg-mem](https://github.com/oguimbal/pg-mem), [Drizzle ORM](https://orm.drizzle.team/) for the tables and queries (the same Drizzle code runs on a real PostgreSQL through `drizzle-orm/node-postgres`), Docker.

- `src/core.ts`: tokens, `authorize` (sign-in, membership, role, channel, plan limit; every decision is written to the audit table), billing intake, notifications and the publishing worker.
- `src/graphql.ts`: the schema and resolvers. Resolvers hold no rules; they call `core.ts`, so a second client gets the same answers.
- `src/db.ts`: Drizzle tables, the schema SQL and the seed data.
- `src/server.ts`: `POST /graphql` (`Authorization: Bearer`, optional `x-client: mobile`), `POST /webhooks/billing` (header `x-signature`: hex HMAC-SHA256 of the body, demo secret in `src/core.ts`), `/api/tick` to move the simulated clock, `GET /health`.
- The clock is simulated in whole minutes so the worker can be driven from the page. There is no real social network, payment provider or email; the demo secrets are public on purpose.
- pg-mem has no `FOR UPDATE SKIP LOCKED` and no array row mode, so the claim is a plain select-then-update inside one transaction and `src/db.ts` adapts the driver; on a real PostgreSQL with several workers the claim should use `SKIP LOCKED`.
- One embedded database is shared by all visitors, so requests run one at a time and **Reset** restores the seed.
