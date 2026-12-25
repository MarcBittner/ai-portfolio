# From a payment requirement to a tested API schema

[![Live demo: off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/payment-requirements-to-graphql-spec)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

A law firm holds clients' money in trust. A written requirement for that software can
leave out a rule, and money moves wrongly. This app reads the text, shows which rules it
states, and tries the bad actions the text left open.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/payment-requirements-to-graphql-spec)**

The requirements, clients and money are invented.

![Rules found in a requirement and the attack results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-requirements-to-graphql-spec/docs/main.webp)

## Try it

Start the app (see Run it), then:

1. Sample 1 is loaded. Press **Analyze**. All six rules are found and all six attacks say ENFORCED.
2. Press **2. Online invoice payments (silent on fees and refunds)**, then **Analyze**. Three rules are found and three attacks say GAP.
3. In the rules table, untick R1. The schema and results change at once, and a fourth gap appears.
4. Press **3. Same intent, plain wording**, then **Analyze**. With no model set up, no rule is found.
5. Read the table under **6. Eval of the keyword baseline**.

## What it does

- **Requirement:** a text box with three samples.
- **Rules found:** six trust account rules, whether each was found, and the sentence that matched.
- **Spec summary:** a short summary from the model, or a fixed template.
- **Generated GraphQL schema:** built from the rules you have ticked.
- **End-to-end attack scenarios:** six bad actions run as GraphQL calls, plus one ordinary flow with expected balances.
- **Eval of the keyword baseline:** precision and recall for each rule.

## How the AI is kept honest

- **A rule only the model found starts unticked.** The model names rule ids and nothing else is taken from that answer. You decide whether to tick it. A keyword match ticks itself, even in a sentence that denies the rule.
- **The attacks run real calls.** Each one gets a fresh ledger in memory and sends GraphQL mutations to the generated schema, then checks the balances or transactions.
- **A model that does not answer is named on screen.** If the call for rule ids times out, gets an error status or lands on the offline tier, the result is keyword rules and a template summary.
- **The keyword baseline has a gate.** On 32 labelled sentences it needs precision of 0.9 and recall of 0.5. It measures the keywords, not the model.

![The same requirement with a rule unticked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-requirements-to-graphql-spec/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[Next.js API routes]
  A --> K[Keyword rules]
  A -->|optional| M[Model gateway]
  K --> E[Schema builder and ledger]
  E --> S[Attack scenarios]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 16, React |
| Schema | graphql-js |
| Model | An optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run eval
npm run build
npm start   # http://localhost:3000
```

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to turn it on. The analyze call asks twice, once for rule ids and once for the summary, and retries a busy gateway.
- **Input:** only the first 2,000 characters of a requirement are read.
- **Sandbox:** `POST /api/graphql?rules=R1,R2` runs a query against the schema for those rules, with a new empty ledger each time.
- **Money** is in whole cents. Refusals by the ledger carry a code such as `TRUST_BALANCE_INSUFFICIENT`.
- **Tests** cover the engine, the attacks, model fallbacks, an injected instruction and the eval gate.
- **Limits:** this is a teaching ledger. It has no payment processor, saved data or sign-in.
