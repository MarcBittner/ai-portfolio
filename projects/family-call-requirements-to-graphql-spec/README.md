# Find what a video call requirement leaves open

[![Live demo](https://img.shields.io/badge/live_demo-on-brightgreen)](https://family-call-requirements-to-graphql-spec.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js](https://img.shields.io/badge/Next.js-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

Families of people in custody are promised free video calls, and a short written requirement can forget
a rule. This app shows which call rules the text states, and tries to break the ones it left out.

**Live demo: [family-call-requirements-to-graphql-spec.demo.tanglement.ai](https://family-call-requirements-to-graphql-spec.demo.tanglement.ai)**

All sample requirements are invented, and no real call is made.

![Rules found and attack results for a sample](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/family-call-requirements-to-graphql-spec/docs/main.webp)

## Try it

1. Open the page and press **Analyze**. The first sample is loaded. The six rules are found, and the six attack scenarios show ENFORCED.
2. Press **2. Online call booking (silent on blocks, length and retries)**, then **Analyze**. Three scenarios show GAP: a blocked contact is called, a call runs past its slot and a retry makes a second call.
3. In the **Enforce** column, tick the box for R4. The gap count drops to 2.
4. Press **3. Same intent, plain wording**, then **Analyze**. The keyword rules find nothing, so the six scenarios show GAP. When a model answers, its proposals read "model only: tick to accept".
5. Scroll to the eval table to see how often the keyword rules are right on 32 labelled sentences.

The box for the model gateway is ticked when the page opens. A line above the rules says who answered, and
a small model can take a while.

## What it does

| Part | What it does |
|---|---|
| Requirement | Three samples or your own text, cut to 2000 characters |
| Rules found | Six fixed rules, who found each one and, for keyword matches, the first sentence that matched |
| Spec summary | A summary from a model, or a template built from the keyword matches when you press Analyze |
| Generated GraphQL schema | A schema generated from the chosen rules |
| Attack scenarios | One attack per rule, plus a reference flow that checks the balances |
| Eval | Precision and recall of the keyword rules, with a pass or fail gate |

The six rules are: free to families, approved slot only, no negative minutes, blocked contacts, slot length
and idempotent connect.

## How the AI is kept honest

- **A model cannot switch a rule on.** A rule found only by the model starts unticked until a person ticks it. A model also cannot untick a keyword match, right or wrong.
- **The attacks are run as real GraphQL operations.** Each starts from its own seeded state, so one does not depend on another. There are six, so a problem outside the six rules goes unnoticed.
- **Keyword matching reads words, not meaning.** The text "Contacts are never blocked." still counts as the blocked contacts rule. Read the matched sentence before trusting a result.
- **The model summary is not checked.** It can add things the text did not say, so treat it as a draft. The label beside it shows whether a model wrote it.

![The scenario table with gaps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/family-call-requirements-to-graphql-spec/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[Analyze route]
  A --> K[Keyword rules]
  A -->|optional| G[Model gateway]
  K --> E[GraphQL schema and resolvers]
  E --> S[Attack scenarios]
  P -->|tick a rule| S
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js, React |
| API | `graphql` with resolvers over an in-memory ledger |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | Vitest, plus the keyword eval |

## Run it

Needs Node. Tested with Node 22.24. No database. From this folder:

```bash
npm ci
npm test
npm run eval
npm run dev   # http://localhost:3000
```

Without `LLM_GATEWAY_URL` the app uses keyword rules and a template summary.

## Technical details

- **Privacy:** with the box ticked and a gateway set, your text is sent to the gateway, with the first `x-forwarded-for` address as a visitor id.
- **Sandbox:** `POST /api/graphql?rules=R1,R2` runs a query against the chosen rules with an empty ledger for each request. It has no sign-in.
- **Slot length:** the rule limits the minutes of one connect call. The same booking can be connected again with a new key.
- **Eval:** the gate passes at precision 0.9 and recall 0.5 or better, averaged over the six rules. It measures the keyword rules and does not score a model.
- **Data:** nothing is stored between requests.
- **Not included:** real video, accounts and storage.
