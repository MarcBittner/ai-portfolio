# Platform service planner for Google Cloud

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gcp-platform-pulumi-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A small platform team gets asked for new cloud services in plain words. Each one has to
fit the rules, the availability target and the money. This app reads the request, writes
the infrastructure programs, checks both and waits for a person to approve.

**Live demo: [gcp-platform-pulumi-ts.demo.tanglement.ai](https://gcp-platform-pulumi-ts.demo.tanglement.ai)**

The company, services and incidents are invented, and applying is simulated.

![A planned service with its gates and approval log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gcp-platform-pulumi-ts/docs/main.webp)

## Try it

1. Keep **New service, passes** and press **Plan it**. A table shows each value read from your text, and six gates pass.
2. Read **Program and guardrail checks**, then open `org/index.ts` in the file list below it.
3. Press **Apply with pulumi up (simulated)** first, which is refused. Press **Approve**, then apply again. The log has three entries and reads "hash chain verified".
4. Choose **Risky ask, blocked** and press **Plan it**. The availability, budget and forbidden-ask gates block it.
5. Under **4. Publish-path SLO alerts**, press **Dead-letter topic filling after a bad deploy** for a page, then **Small error rate that never goes away** for a ticket.

## What it does

| Part | What it does |
|---|---|
| Ask for a service | Takes a request and shows what was read and who read it: model, parser or default |
| Gates | Region, availability target, budget, private data in production, forbidden asks, program checks |
| Generated Pulumi programs | Organization and stack programs, stack settings, alert rules and a deploy workflow |
| Publish-path SLO alerts | Five incident shapes, each judged as page, ticket or no alert, with a note |
| Eval | Runs eight hand-labelled requests and the five incidents without a model |

## How the AI is kept honest

- **A model value is matched against the request before use.** Numbers, environments and the region must appear in the text, and the built-in parser wins a disagreement. The limit: these are plain text matches, so a model can pick another piece of the text as the service name, which goes into the programs, or a wrong short region.
- **Programs are written by a small emitter and read back before approval.** The TypeScript compiler API parses them and checks settings such as private ingress and dead-letter topics. The limit: they are not compiled against the Pulumi Google Cloud types or applied.
- **Apply waits for approval.** The server refuses to apply a change that is not approved, and a blocked change cannot be approved. The limit: there is no sign-in, so a visitor can type a name and approve.
- **An incident note's digits are compared with the facts.** A model writes the note from computed facts, and a number in digits that the facts do not hold brings back the plain facts. The limit: the match is crude, so ".1" reads as 1, and spelled-out numbers pass.
- **Forbidden asks are matched by patterns.** Some wordings of a public bucket, admin access or skipping approval are caught and block the change. The limit: others pass, such as "without approval".

![A risky request blocked by three gates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gcp-platform-pulumi-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One web page] --> S[Node server]
  S -.->|optional| M[Language model]
  S --> I[Parser]
  I --> E[Program emitter]
  E --> R[Compiler checks and guardrail simulation]
  R --> G[Six gates]
  S --> A[Approval and hash-chained log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, `node:http` |
| Checks | TypeScript compiler API |
| Output | Pulumi programs for Google Cloud, as text |
| Tests | `node --test`, `yaml` to read the generated YAML |

## Run it

Needs Node 22.

```bash
cd projects/gcp-platform-pulumi-ts
npm ci
npm test
npm run eval
npm start
```

Then open http://localhost:8080. No cloud account or model is needed. `LLM_GATEWAY_URL` can point at a chat completions service that needs no key and no model name.

## Technical details

- **Privacy:** there is no sign-in. With a model configured, your request text and network address are sent to it.
- **Limits:** a plain-text request is 10 to 600 characters. A capital one-letter name right after a word such as "Add" gives an internal error. State lives in memory for 200 sessions.
- **Gates:** regions are four in North America; availability from 99.0 to 99.95; monthly cost is estimated from a fixed price per environment, plus a fixed extra for customer-private data.
- **Guardrails:** the generated deny policy covers audit logs and service account keys. The location rule is simulated, and written to the programs as a resource location constraint.
- **Alerts:** one table of burn-rate windows produces both the Prometheus rules file and the panel. The panel runs made-up error series against 99.9%.
- **Tests:** 16 tests cover the parser, gates, generated programs, guardrail probes, approval order and alerts.
- **Not included:** VPC connector, load balancer, Pulumi state backend or service agent key grants.
