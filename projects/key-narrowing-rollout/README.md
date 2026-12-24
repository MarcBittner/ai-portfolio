# Narrow old API keys without breaking a pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://key-narrowing-rollout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)
![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

Many companies have keys from years ago that can do everything, and nobody knows what they are used for. This app works out what each key really needs, tests that on later history, watches live calls, and switches one key at a time. If a call is refused that nobody expected, the key goes back by itself.

**Live demo: [key-narrowing-rollout-demo.tanglement.dev](https://key-narrowing-rollout-demo.tanglement.dev)**

The company, its graphs and its pipelines are invented.

![Twelve keys, what each could do and what it did](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/key-narrowing-rollout/docs/screenshot.png)

## Try it

1. Press **Narrow the first key**. The key can do 158 things and did 8. The proposal keeps those 8.
2. Open **preview-bot** and press **Watch live calls**. The next preview has a new name, so a list would refuse it. Press **Allow names that start with pr-**.
3. Open **nightly-sync**, press **Watch live calls**, then **Stop reports from gateway B**. The switch is blocked and says how many calls are missing. Press **Start reports from gateway B**.
4. After 20 watched seconds press **Narrow it now**, then **The owner changes the job**. One call fails, nothing is written, and the key goes back.
5. Press **Leak the key**, then **Revoke**. You see which of eight attacks worked, and how fast each gateway refused.

**3-minute tour** walks through the same steps. **Use your own export** takes an audit log in CSV.

## Screens

| Screen | What it does |
|---|---|
| All keys | What each key could do, did, its state, and measured times, targets and memory |
| One key | Proposal, test on later history, live calls, attacks, last traces |
| Use your own export | Per key: what to grant, what was seen once, keys nobody uses |

## Why it is built this way

- **The whole operation is checked first.** Aliases, fragments, variables, defaults and lists become pairs of action and resource before anything runs. One missing permission refuses the whole change. In a query, only that field is `null`.
- **Rare use is a question, not a guess.** A use seen once, or with a rhythm longer than a third of the window, goes to the owner.
- **Missing data stops the switch.** Gateways number their calls and batches, so gaps and silence are visible. If reports are lost for good, the range is named and watching starts again.
- **Going back does not need the control process.** The gateway that refuses changes the state itself, in one conditional update, so two refusals make one switch.
- **A thief cannot open a key with a dangerous call.** Deleting, routing, inviting, keys and audit export never put a key back if it did not use them before. Other refusals do, and until you revoke it a stolen key is then wide again. That is the price.

![A refused operation with the line that caused it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/key-narrowing-rollout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Callers] -->|key or 5 minute token| A[Gateway A]
  P --> B[Gateway B]
  A & B -->|numbered batches| C[Control: tokens, collector, rollout, page]
  A & B --> D[(PostgreSQL)]
  C --> D
  D -->|LISTEN: changed keys| A & B
  U[Browser] --> C
```

## Stack

| Layer | Choice |
|---|---|
| API | TypeScript, Node.js 22, Fastify, the `graphql` package |
| Tokens | OAuth 2.0 client credentials with `oidc-provider`, permissions as `authorization_details` (RFC 9396) |
| Data | PostgreSQL 17 |
| Measuring | OpenTelemetry traces, Prometheus text at `/metrics` |
| Page | React, Vite |
| Tests | Vitest, fast-check |

## Run it

Needs Docker.

```bash
docker build -t key-narrowing-rollout .
docker run --memory 512m -p 8080:8080 key-narrowing-rollout
```

For the command line and the tests, with Node 22 and a PostgreSQL server:

```bash
npm ci && npm run build
npx narrow audit.csv --out grants.json
DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app npm test
```

## Technical details

- **Revoking:** `oidc-provider` cannot revoke signed tokens, so gateways keep their own list, by `LISTEN` and a check every two seconds. After 30 seconds without a fresh list they refuse changes and still allow reads, for five minutes at most. The price: when control stays down, pipelines that write stop first, then all, and a key revoked in that time could still read.
- **Smallest set:** exact up to 12 environments per action, greedy above; the page says which. The result always covers every call seen.
- **History:** 260,280 calls, made by running the callers through the same decision code with a fast clock.
- **Measured here:** five live visitors, 17 calls a second, one CPU: 326 MB for the whole container, median decision 0.15 ms. Nothing larger was run.
- **Audit log:** a change and its record are one transaction. The application's database role cannot update or delete a record.
- **Privacy:** each visitor has their own organisation, removed after an hour. An export of up to 5 MB is read in memory and never stored.
- **Limits:** the callers are thirteen loops in one process. An export cannot say what else exists, so only names seen are proposed.
- **Not included:** sign-in for people (it would sit in front of the page's `/api`), splitting a shared key, a role editor, federation of several GraphQL services.
