# Creator publishing core: plan, schedule and publish posts

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/creator-publishing-core/README.md#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A small team that posts for a creator brand has to know who may publish, what the plan pays for and what
happened to a post when a social channel refused it. This app is that shared core: sign-in roles, a
monthly post allowance, billing, notifications and a publishing run with retries.

**Live demo: [not running now, see Run it](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/creator-publishing-core/README.md#run-it)**

The brand, people and posts are invented. Publishing, email and payment are simulated.

![The post queue with the plan and usage counters](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-publishing-core/docs/main.webp)

## Try it

Start the app first (see Run it), then sign in as the member marked Creator.

1. Press **Draft caption with AI**, then **Save draft**. The page says whether a model or the rules template wrote the caption.
2. Press **Schedule in 1 hour** on "Spring launch": the count reaches 5 / 5. Press it on "Weekend styling notes": refused with QUOTA_REACHED.
3. Open **Billing**: refused for this role. In **Acting as**, choose the owner, open **Billing** again and press **Create upgrade invoice** for pro ($18.00 right after a fresh start). Press **Deliver invoice.paid webhook**, then **Redeliver same event id**: the second delivery changes nothing.
4. Choose the manager. In **Notifications**, switch on email for post_published. In **Pipeline**, press **Run due pipeline now** twice: X is rate-limited once, then succeeds. The email delivery log gains a row.
5. Choose the creator, open **Mobile** and press **Run due posts**: the server refuses.

## What it does

| Part | What it does |
|---|---|
| Queue | Draft a caption, save a post and schedule it |
| Permissions | A table of the permissions listed for each role |
| Billing | Plan, usage, prorated upgrade invoices and the payment event log |
| Notifications | In-app inbox, preferences and the simulated email log |
| Pipeline | Publishes due posts |
| Mobile | A React Native screen on the same GraphQL API, drawn with react-native-web |

## How the AI is kept honest

- **The model only drafts a caption.** It does not schedule or publish. An empty or failed reply gives the rules template, a long one is cut to the channel's limit, and the page says which wrote it. The limit: what the words say is not checked.
- **Roles are checked on the server.** Creating, scheduling, publishing, billing and connecting a channel are compared with the role table. The limit: there are no passwords, so a visitor can pick another member, and resetting the demo needs only a sign-in.
- **The allowance is checked at scheduling.** Scheduling a draft when the month's count is full is refused. The limits: two requests sent at the same moment can both pass, posts made in the app count in the month they were created, and a failed post stops counting.
- **A redelivered payment event is ignored.** After the first delivery, the same event id or a second event for that invoice changes nothing. The limits: two sent at the same moment can both apply, and an older unpaid invoice can be paid later and move the plan back down.
- **A publish attempt is claimed once.** A job run is unique for a channel target and attempt number, and a target fails after three attempts. The limit: nothing runs on a timer, so retries wait for someone to press run.

![The pipeline after a rate-limited first attempt](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-publishing-core/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React web page] -->|GraphQL| A[Apollo Server]
  M[React Native screen] -->|GraphQL| A
  A --> C[Permissions, billing, posts, scheduler, notifications]
  C --> D[(SQLite in memory, Drizzle)]
  A -->|caption only| G[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19, Tailwind CSS 4 |
| API | GraphQL with Apollo Server and Apollo Client |
| Data | Drizzle on SQLite through `sql.js` |
| Phone screen | React Native components with `react-native-web` |
| Tests | Vitest |

## Run it

Tried with Node 22.

```bash
npm ci
npm run typecheck
npm test
npm run dev
```

Open http://localhost:3000. Set `LLM_GATEWAY_URL` to a chat completions gateway for model captions; the app sends it no key and no model name. Without it the template writes them.

## Technical details

- **Privacy:** visitors of one server share one database. With a gateway set, **Draft caption with AI** sends it the brief, cut to 300 characters. Do not enter real details.
- **Data:** seeded in memory when first needed and on **Reset demo**, which signs you out.
- **Payment:** "Deliver invoice.paid" is a button that calls a GraphQL mutation; there is no payment provider and no signature check.
- **Proration:** the price difference times the days left, divided by a 30 day period.
- **Tests:** permissions, billing and repeated events, notifications, the scheduler, captions and the GraphQL API.
- **Not included:** real channel APIs, real email, real payments and passwords.
