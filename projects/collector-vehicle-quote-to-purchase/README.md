# Collector car insurance: quote, apply and buy

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://collector-vehicle-quote-to-purchase-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

Someone buying insurance for a collector car wants a price they can understand, then a policy, without
errors along the way. This demo takes one customer from quote to bound policy and shows each factor in
the price. It also shows the manager's side: whether a software change is safe to release, and whether a
quarterly plan fits.

**Live demo: [collector-vehicle-quote-to-purchase-demo.tanglement.ai](https://collector-vehicle-quote-to-purchase-demo.tanglement.ai)**

The people, policies and prices are invented, and no insurance is sold.

![The quote screen with each rating factor and the running premium](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/collector-vehicle-quote-to-purchase/docs/main.webp)

## Try it

1. Press **1. Quote a 1994 Porsche 911**. The total due today reads $671.91, a premium plus a policy fee, above a table of the rating factors.
2. Press **2. Verify identity (OIDC)**, then **3. Submit application**. The token checks are listed, then an application number with the rate locked for 30 days.
3. Press **4. Sign and bind policy**, then **5. Query the policy via GraphQL**. You get a policy number, the payment schedule and an audit trail, then the same policy as JSON.
4. Press **6. Readiness: no rollback plan (+ model)**. The verdict is BLOCK on rule OPS-01. A source line says whether the explanation came from the model or the built-in template.
5. Press **7. Team plan: over-allocated quarter**. The verdict is REVISE: 115% of capacity is allocated, and the planned points leave too little buffer.

## Screens

| Screen | What it does |
|---|---|
| Quote, application and purchase | Price a car, check identity, apply, sign, pay by one of two plans and read the policy back |
| Change readiness review | Checks facts about a software change against 27 written rules and gives SHIP, BLOCK or NEEDS-INFO |
| Team health and quarterly plan | Checks a team's hiring, coaching, load and capacity split and gives ON-TRACK, REVISE or NEEDS-INFO |

## How the AI is kept honest

- **Code decides the verdict, and the model only explains it.** Rules run first. The model is asked about failed or missing rules, and a reply that names a code such as OPS-01, set apart from other text and not on that list, is swapped for the template. The limit: codes written in other ways, and the rest of the wording, are not checked.
- **The price is worked out on the server.** The application is priced again from the quote inputs, so a total sent with the request is ignored. The limit: the inputs, such as miles and driving record, are taken as the customer states them.
- **One application binds one policy.** Buying needs a one-time token and a retry key. A repeat with the same key returns the same policy, and a bound application is refused a new token. The limit: submitting again makes a new application, and that one can be bought too.
- **A missing fact is not a pass.** A rule whose fact is not given is marked missing, and the verdict is NEEDS-INFO unless another rule fails. The limit: with zero open roles, the hiring panel rule passes without its fact.

![A blocked change with the failed rule and the source of the explanation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/collector-vehicle-quote-to-purchase/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Next.js route handlers: REST and GraphQL]
  A --> L[lib: quote, identity, application, purchase]
  A --> R[lib: readiness and team rules]
  L --> M[(In-memory store and audit log)]
  R --> N[Narration]
  N -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19 |
| APIs | REST route handlers and GraphQL over the same quote engine |
| Model | A chat completions gateway, optional |
| Tests | Jest |

## Run it

Tried with Node 22.

```bash
npm ci
npm test
npm run dev
```

Then open http://localhost:3000. Set `LLM_GATEWAY_URL` to use a model; the app sends it no key and no model name. Without it the template writes the explanation.

## Technical details

- **Identity and payment are stand-ins.** The sign-in step follows the shape of OpenID Connect with PKCE in one round trip. Its signing key is derived from a label in the source. No card is charged.
- **Privacy:** visitors share one memory store, and `/api/policies` returns the bound policies of all of them, with the insured name and a masked email. Do not type real details.
- **Money:** premiums and payments are rounded to whole cents, and the first of six monthly payments takes the remainder.
- **Audit:** each entry after the first holds a hash of the one before it, and `/api/policies` reports whether the chain still matches.
- **Data:** a small catalog of cars written into the code. Applications and policies are lost on restart.
- **Tests:** quote arithmetic, identity, purchase rules, both rule sets and GraphQL.
- **Not included:** a database, a real identity provider and real payments.
