# Scheduling posts: one set of rules for web and phone

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://creator-scheduler-shared-core.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![pg-mem](https://img.shields.io/badge/database-pg--mem-336791)](https://github.com/oguimbal/pg-mem)

A team plans social posts together. Not everyone may post, the free plan has limits, and publishing sometimes fails halfway. In this small scheduler those rules live in one server, so a web screen and a phone screen get the same answer.

**Live demo: [creator-scheduler-shared-core.demo.tanglement.ai](https://creator-scheduler-shared-core.demo.tanglement.ai)**

The people, workspaces and posts are invented, and the social channels are simulated.

![The scheduler with a request, the server's decision and the post table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-scheduler-shared-core/docs/main.webp)

## Try it

The demo is shared, so start clean.

1. Press `Reset the demo data`. Then press the button marked `(viewer)`, then `Mobile` and `Schedule`. The answer is DENIED ROLE_TOO_LOW, and the audit log shows the request came from mobile.
2. Press the button marked `(editor)`, type 30 in the minutes box, and press `Schedule` four times. Three posts are stored. The fourth is refused with PLAN_LIMIT.
3. Press `Upgrade to pro`, then `Send the last event again`. You see "plan set to pro", then "duplicate event ignored".
4. In the second dropdown pick `Channel accepts it but the reply is lost`, type 5 in the minutes box, and press `Schedule`. Press `Advance 5 min` twice. The post shows as published after 2 tries.

## What it does

| Part | What it does |
|---|---|
| `Guided path (about three minutes)` | Six buttons that run ready-made sequences |
| `1. Who is calling?` | Choose who calls, and from which client |
| `schedule a post` | Schedule a post and move the simulated clock |
| `Payment provider events (signed)` | Upgrade, downgrade, repeat an event, fail a payment |
| `The request and the decision` | Shows the server's answers |
| `Posts` | Status and tries of each post, and the last error of one not yet published |
| `Notifications for the signed-in person` | Recorded in-app and email copies for the picked person, taken from the newest 30 |
| `Audit log` | Recent entries from the permission check |

## Why it is built this way

- **Scheduling and cancelling share one permission check.** It tests sign-in, membership and role, and for a new post the plan. The limit: cancelling looks the post up before that check, and publishing later does not check again, so a post scheduled on pro still goes out after a downgrade.
- **A repeated billing event id is ignored.** Ids are stored, and a plan change is skipped if its timestamp is not newer than the stored one. The limit: an event that errors midway still uses up its id.
- **A retry after a lost reply reuses the same key.** The simulated channel looks the key up before storing a post. The limit: that channel is a table in the same database, not a real network.
- **A stuck post is picked up again.** A post being published carries a lease of 5 simulated minutes; when it runs out, the next worker pass claims it. The limit: the crash is staged by a tag in the post text.
- **Failed sends wait longer each time.** A temporary failure on the first, second or third try waits 2, 4 or 8 minutes; on the fourth it marks the post failed. A try lost to a crash counts. A rejected post fails at once. The author and the workspace owners get a notification.

![A post retried after its reply was lost, then published](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-scheduler-shared-core/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[HTML page] --> G[GraphQL API]
  P --> H[billing and clock endpoints]
  G --> C[core rules]
  H --> C
  C --> D[(in-memory database)]
  C --> S[simulated channel]
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript, run directly by Node.js with no build step |
| Server | Node's built-in HTTP server |
| API | GraphQL with `graphql` |
| Queries | Drizzle ORM |
| Database | pg-mem, a Postgres-style database held in memory |
| Screen | One HTML file with its script inline |

## Run it

Tried on Node.js 22; the manifest asks for 22.18 or newer.

```bash
cd projects/creator-scheduler-shared-core
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

**Privacy.** `POST /api/login` hands out a token for any of the four demo people with no password, and `/api/state` shows the notifications and audit log without sign-in. Do not put real data in it.

**Limits.** The server refuses POST bodies over 16 KB. One clock tick request can move at most 240 minutes. Requests that touch the schedule run one at a time. Data lives in memory and is lost on restart, and anyone can reset it.

**API.** `POST /graphql` takes a bearer token and an optional `x-client: mobile` header. `POST /webhooks/billing` expects an HMAC-SHA256 signature in `x-signature`. Cancelling a post is available only through the API. A request with the header `x-quiet: 1` is checked but leaves no audit row.

**Tests.** `npm test` covers tokens, roles, plan limits, billing replays, retries and lease recovery.

**Not included.** A real social network, payment provider, email delivery, a phone app (the phone screen is a box on the page), or a way to change mutes and members.
