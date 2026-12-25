# Classroom AI cost router

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://classroom-ai-cost-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PGlite](https://img.shields.io/badge/PGlite-336791)](https://pglite.dev/)

A school platform with several AI tools pays for its model calls. This app shows which model
size should serve each tool, what the month will cost, and what to change when back-to-school
traffic would break the budget.

**Live demo: [classroom-ai-cost-router.demo.tanglement.ai](https://classroom-ai-cost-router.demo.tanglement.ai)**

The districts, traffic, prices and recorded outputs are made up.

![Spend and model choice for each classroom tool](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/classroom-ai-cost-router/docs/main.webp)

## Try it

1. Under "Spend and routing by tool", move the **Quality floor** slider to 100% and watch the bill rise. Put it back to 90%, then tick **Simulate provider A outage**.
2. Press **Apply back-to-school load**. A "Budget breach" alert names the day the money runs out. Press **Approve** on the proposed changes, one at a time.
3. Press **Sample: note with student data**, then **Run**. The page shows the text with the email, phone, id and name swapped for placeholders. Then run **Sample: jailbreak**: it is blocked.
4. Press the button "View as cedar-county". The rows change, and the three attempts to cross the boundary read "held".

## What it does

| Part | What it does |
|---|---|
| Spend and routing by tool | Picks a model for five tools and totals the monthly cost |
| Back-to-school budget alert | Applies seasonal traffic, warns about the budget and proposes savings |
| Send a live request | Guards the text, calls a model and grades the reply with code |
| District isolation | Shows one district's usage and three boundary queries |
| Evals and the release gate | Shows what the guard catches and misses on a labelled set |

## How the AI is kept honest

A model writes the live replies. Routing, cost, redaction and grading are ordinary code.

- **Quality sets the floor, price picks within it.** Each tool takes the cheapest available model whose size passes that tool's checks at least as often as the floor. If models are available but none passes, the best of them is used and flagged. The student tool's floor stays at 90% or higher. Limit: pass rates come from a handful of made-up outputs, so they say nothing about a real model.
- **Known identifier patterns are replaced before the model call.** The patterns look for a few written forms of email, social security number, phone, student id, birth date and a name after words like "student named". Limit: other forms get through or are only partly replaced, such as a bare first name, "born April 11, 2015" or a phone number typed without separators.
- **A request whose first 600 characters match a block pattern gets no model call.** Jailbreak and unsafe phrases are matched by pattern. Limit: a reworded one gets through, and the eval table lists one.
- **A saving applies when a person approves it.** The alert proposes changes and recalculates the savings it still shows. Limit: approval is a click held in the page, with no sign-in and no stored record.
- **District rows are separated by a database policy.** The page's queries run as an unprivileged role, and the policy compares each row with the district set for that transaction. Limit: the district viewed comes from the page's request, not from a login, and new usage is recorded to maple-unified.

![A guarded request and its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/classroom-ai-cost-router/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> P[/api/plan/] --> R[router.ts]
  B --> U[/api/run/] --> G[guard.ts]
  G -->|not blocked| L[llm.ts] --> W[model gateway]
  L -.no answer.-> S[recorded sample]
  U --> Gr[graders.ts]
  U --> D[(PGlite with row level security)]
  B --> I[/api/rls/] --> D
  B --> E[/api/eval/]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 16, React 19 |
| Data | PGlite, in process, with a row level security policy |
| AI | model gateway (chat completions format), with recorded samples as the fallback |
| Tests | Vitest, a type check and an eval script |

## Run it

Needs Node.js 20.9 or later.

```bash
cd projects/classroom-ai-cost-router
npm ci
npm run typecheck
npm test
npm run eval
npm run dev   # http://localhost:3000
```

Set `LLM_GATEWAY_URL` for live replies. The request names no model and sends no API key.

## Technical details

- **Model names:** `a-small`, `b-mid` and the rest are invented tiers with invented prices. Live text comes from whatever the one gateway runs.
- **Reply checks:** failed checks are shown on the page. This demo does not withhold or retry the reply, though the page says a production version would.
- **Privacy:** the gateway receives the tool's instructions, the guarded text, a reply length cap and the visitor's forwarded address. The model's reply is graded for personal data but not edited.
- **Input:** request text is cut to 600 characters.
- **Limits:** the guard is pattern based. Cache hit rates and traffic multipliers are assumptions in `lib/catalog.ts`.
- **Data:** usage is held in memory and reseeded at restart.
- **Tests:** routing, the budget alert, outage failover, redaction, graders, the eval gate and the isolation policy.
- **Not included:** accounts, a real price list and a trained classifier.
