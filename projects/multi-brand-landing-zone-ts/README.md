# Landing zone planner for new AWS accounts

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-brand-landing-zone-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A business running several brands on AWS wants to add one more. You describe the new account
in plain words. The app writes the infrastructure code, checks the request and the code, and waits for a
person to approve.

**Live demo: [multi-brand-landing-zone-ts.demo.tanglement.ai](https://multi-brand-landing-zone-ts.demo.tanglement.ai)**

The brands, requests and traffic are invented. Applying a change is simulated, so no real cloud is touched.

![The planner after a request: what was read from it, the gates and the change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-brand-landing-zone-ts/docs/main.webp)

## Try it

1. Keep **New brand, passes** and press **Plan it**. A table shows each value and whether the model, the built-in parser or a default supplied it. The gates below it show pass.
2. Press **Apply with pulumi up (simulated)** before approving. The page answers that the change is not approved.
3. Press **Approve**, then **Apply with pulumi up (simulated)**. The audit log shows three linked entries.
4. Press **Risky ask, blocked**, then **Plan it**. The availability, budget and forbidden-request gates show BLOCK, and both action buttons are disabled.
5. Under **Checkout SLO alerts**, pick an incident. The payment outage pages someone, the slow leak opens a ticket and the short blip raises no alert. **Run the offline eval** scores the parser, the gates and the alert rules.

## What it does

| Part | What it does |
|---|---|
| Request | Reads brand, environments, region, availability target, monthly budget and card payments |
| Gates | Region, availability target, budget, production account for card data, forbidden requests, program checks |
| Change approval | A blocked change cannot be approved. A proposed one needs Approve before apply |
| Generated Pulumi programs | An organization program, one stack per environment, alert rules, a pipeline file and their config files |
| Checkout SLO alerts | Runs made-up error rates through burn-rate rules and writes a short note |
| Eval | Scores the parser, gates and program checks on hand-labelled requests, and the alert rules on their incidents, without a model |

## How the AI is kept honest

- **A model value is checked against the request.** A model value is kept only if the app's own text rules find support for it, and the rule parser wins where the two differ. Where the parser reads nothing, a model brand or region that is only a fragment of the request can get through.
- **The programs are built by code and then read back.** A small TypeScript emitter writes them, and the compiler API looks for the access block, encryption, private cluster endpoint and budget. It does not type check or deploy the programs.
- **Apply needs an approval first.** The server refuses to apply a change that is not approved, and refuses to approve a blocked one. The approver name is free text, with no sign-in.
- **A note's numbers are compared with the facts.** If the model's note has a number in ordinary digits that the facts do not have, the facts are shown instead. A changed sign or decimal point, a spelled number or a wrong word can still pass.

![Generated programs with their program and guardrail checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-brand-landing-zone-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> P[Rule parser]
  S -.optional.-> M[Model endpoint]
  P --> E[Code emitter]
  E --> R[Compiler checks and policy simulation]
  R --> G[Gates]
  G --> A[Approve and apply, audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node, `node:http`, no web framework |
| Page | One static HTML file with its own script |
| Checks | TypeScript compiler API and a small policy simulator |
| Model | Off unless `LLM_GATEWAY_URL` is set. Requests go to its `/v1/chat/completions` route with no key and no model name |
| Storage | In memory |
| Tests | Node's built-in test runner |

## Run it

Needs Node. The container image uses Node 22.

```bash
cd projects/multi-brand-landing-zone-ts
npm ci
npm test
npm run eval
npm start   # http://localhost:8080
```

## Technical details

- **Sessions:** the server keeps the 200 most recently used.
- **Audit log:** each entry is hashed together with the hash before it, and the server rechecks the chain after a plan, approval or apply that goes through. The log is not signed.
- **Limits of the gates:** the approved regions are us-east-1, us-east-2 and us-west-2. Targets from 99.0 to 99.95 percent pass. The parser is a set of text patterns built for forms like 99.9% and $18,000, so compare the table with what you meant. Cost is a fixed figure per environment, plus one for card data, not a quote from AWS.
- **Policy simulation:** the app's own simulator tries a list of actions against the guardrail policy. It is not the AWS policy evaluator.
- **Tests:** they include the program review, the parser, the approval rules, the audit chain, the burn-rate scenarios and the generated YAML.
