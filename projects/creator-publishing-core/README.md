# Creator publishing core

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg?branch=main)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Next.js](https://img.shields.io/badge/Next.js-15-000?logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=000)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178c6?logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![GraphQL](https://img.shields.io/badge/GraphQL-Apollo-e10098?logo=graphql&logoColor=white)](https://www.apollographql.com)
[![Drizzle](https://img.shields.io/badge/Drizzle-SQLite-c5f74f?logo=drizzle&logoColor=000)](https://orm.drizzle.team)

**Live demo: https://creator-publishing-core-demo.tanglement.ai**

Lumen Studio is a fictional creator brand that plans and publishes posts across Instagram, X, LinkedIn and Pinterest. A creator platform like this is only as good as the shared core underneath it: sign-in, who is allowed to do what, what their plan pays for, what they get notified about, and what happens to a scheduled post at 3am when a channel API rate-limits.

This app is that core with one working vertical slice through it. A post is a database row (Drizzle schema), written and read through GraphQL resolvers (Apollo Server), rendered in React 19 components on the web and in a React Native screen on a phone-sized surface. Every surface calls the same resolvers, so the permission, quota and pipeline rules are the same everywhere.

A separate project in the same pattern as [demurrage-invoice-auditor-ts](../demurrage-invoice-auditor-ts) (TypeScript, GraphQL, React) and [devprod-agent-run-host](../devprod-agent-run-host) (shared model gateway with a labelled rules fallback). Both keep running unchanged.

## Try it (about three minutes)

1. **Sign in as Cleo (creator).** The queue shows the seeded posts and 4 of 5 scheduled posts used this month. Press **Draft caption with AI**, then **Save draft**. The page says whether the shared model or the rules template wrote the caption (the model is used when a gateway is configured; the template otherwise).
2. **Schedule the two drafts.** Scheduling *Spring launch* takes the workspace to 5 of 5. Scheduling *Weekend styling notes* is refused with `QUOTA_REACHED: Starter plan allows 5 scheduled posts this month`. A `quota_reached` notification is recorded for the owner and for Cleo.
3. **Open Permissions, then Billing.** As Cleo, Billing is refused with `FORBIDDEN: Role "creator" cannot billing:view`. The matrix on the Permissions tab is the server's own role table.
4. **Switch to Aisha (owner) and open Billing.** Create the Pro upgrade invoice: the prorated amount is $18.00 when 18 of 30 days are left. Creating it does not change the plan. Press **Deliver invoice.paid webhook**: the plan moves to Pro and the quota rises to 30. Press **Redeliver same event id**: `applied=false, duplicate=true`; the event id is a primary key, so a repeated delivery changes nothing. Now **Connect** LinkedIn under Channels (only allowed after the plan fits).
5. **Switch back to Cleo and schedule the blocked draft.** It now succeeds under Pro.
6. **Open Pipeline.** As Cleo, **Run due pipeline now** is refused (`post:publish`). Switch to **Ben (manager)** and run it: the seeded due post publishes to Instagram, while X is rate-limited on its first attempt (simulated) and scheduled for retry. Run again: X succeeds on attempt 2 and the post completes. Run a third time: nothing is due and nothing publishes twice.
7. **Open Notifications.** See the left notifications, mark them read, and toggle this member's in-app/email preferences. Turn email on for `post_published`, publish another post, and the simulated delivery log gains a row. No real email is sent.
8. **Open Mobile.** A React Native screen rendered with react-native-web reads the same GraphQL API and shows the member's own queue. As Cleo, **Run due posts** is refused by the server; as Ben it runs.

Everything is fictional, state is in memory and rebuilds on restart, and the **Reset demo** button reseeds the workspace. Channel publishing, email delivery and the card payment webhook are simulated; the database, GraphQL API, permission checks, quota math and idempotency are real code.

## Why it is built this way

- **One squad owns the whole slice.** The schema, resolvers, React components and mobile screen live in one small project, and every change, refusal and publish is recorded in the activity log with the member who did it. There is no handoff at a layer boundary.
- **The shared core has to be right.** Role checks, workspace isolation, quota entitlement, proration math and webhook idempotency are plain functions with tests, not prompt logic. Every resolver re-checks them; the browser is never trusted.
- **A model drafts prose, code decides.** The only model call turns a brief into a channel caption through the shared gateway. Code checks the reply against the channel's length limit and shape, and falls back to a deterministic template, saying which one answered and why.
- **The 3am path is boring on purpose.** Each pending (post, channel) target is claimed once through a unique `(target_id, attempt)` job run, retried up to three attempts, then marked failed or published and notified with a dedupe key.

## Technical details

**Stack:** Next.js 15 (App Router, standalone output), React 19, TypeScript, Tailwind CSS 4 with Radix primitives, Apollo Server 4 over a GraphQL schema (graphql-js) and Apollo Client, Node.js, Drizzle ORM on SQLite through sql.js (in-process, no native module; the schema mirrors PostgreSQL tables), Vitest. The phone screen is a React Native component rendered with react-native-web.

| Path | What it holds |
| --- | --- |
| `lib/schema.ts`, `lib/ddl.ts` | Drizzle schema and the SQLite DDL it mirrors |
| `lib/seed.ts` | Lumen Studio, four members, channels, five posts, plans and prefs |
| `lib/auth.ts`, `lib/context.ts` | Opaque session tokens in a sessions table; member per request |
| `lib/permissions.ts` | Role matrix, ownership rule, workspace scoping |
| `lib/billing.ts` | Plans, usage, proration, invoices, idempotent `invoice.paid` webhook, channel connect |
| `lib/notifications.ts` | Role-based recipients, per-member channel prefs, dedupe keys, inbox and delivery log |
| `lib/scheduler.ts` | Due-post runner: claim once, retry, complete or fail, notify |
| `lib/posts.ts` | Post creation, scheduling, quota check, workspace state |
| `lib/captions.ts`, `lib/llm.ts` | Shared-gateway caption drafting with validation and template fallback |
| `lib/graphql.ts` | Schema, resolvers, `AppError` to GraphQL error codes, Apollo Server |
| `app/api/graphql/route.ts` | `POST /api/graphql` with `Authorization: Bearer <token>` |
| `app/page.tsx`, `components/MobileScreen.tsx` | React 19 web UI and React Native screen |
| `tests/` | Permission, billing/proration/idempotency, notification, scheduler, caption and GraphQL API tests |

Run it:

```sh
npm ci
npm run typecheck
npm test
npm run build
npm start          # http://localhost:3000, GET /health
```

In the container (`Dockerfile`): `$PORT` (8080), `GET /health`, non-root, 256 MB. Set `LLM_GATEWAY_URL` to an OpenAI-compatible chat endpoint to enable the model for captions; without it the rules template answers and the UI says so.

Limits: one shared in-memory database for all visitors (Reset demo reseeds it), four seeded members, simulated channel APIs and email delivery, no real Stripe calls. The permission matrix has four fixed roles; per-post authorship is the only row-level rule.
