# gcp-platform-pulumi-ts

A small platform team owns everything an API-docs company runs on Google Cloud: Cloud Run services, Pub/Sub with dead-letter topics, GCS artifact buckets, KMS keys, budgets and the infrastructure code behind them. A new service is requested in plain words. A TypeScript service plans it, checks it against the organization's guardrails, region list, availability target and monthly budget, and writes the Pulumi TypeScript programs that would build it. A person approves before anything is applied.

**Live:** https://gcp-platform-pulumi-ts.demo.tanglement.ai. The company, services and traffic are fictional, and nothing touches a real cloud.

## Try it in three minutes

1. Keep **New service, passes** and press **Plan it**. The table shows each value and whether the model or the parser read it. Six gates pass.
2. Under **Generated Pulumi programs**, each file is parsed with the TypeScript compiler and checked: Cloud Run ingress is internal and load balancer only, no `allUsers` invoker, every Pub/Sub subscription has a dead-letter topic, the artifacts bucket enforces public access prevention and uses a customer-managed key, the key rotates, secrets replicate only to the stack region, one budget exists. Nine guardrail probes run against the generated deny policy (for example deleting a log sink is denied, and creating a VM outside the approved region is denied).
3. Press **Apply** before approving: it is refused. **Approve**, then **Apply**. The audit log holds three chained entries and the page re-verifies the hash chain.
4. Open `org/index.ts` (folders, projects, the organization policy constraints and the IAM deny policy) and `stacks/openapi-mock-server-prod/index.ts` (KMS, Cloud Run, Pub/Sub with dead-letter, GCS, Cloud Scheduler, budget). Also in the list: the Pulumi project and stack files, the publish-path burn-rate rules and the preview and apply pipeline.
5. Pick **Risky ask, blocked** and plan it. A public bucket, admin access, skipping approval, an impossible availability target and a budget that cannot work are all refused, with reasons.
6. Under **Publish-path SLO alerts**, compare the dead-letter backlog after a deploy (page) with the slow leak (ticket) and the short cold-start blip (nothing).
7. Run the offline eval.

## Why this fits a platform engineer who owns IaC on Google Cloud

- Infrastructure is real software here: the programs are emitted and inspected as TypeScript, not templated YAML, and the same compiler API that parses them drives the review rules.
- The stack is the one a small SaaS platform team runs: Pulumi in TypeScript, Cloud Run for stateless services, Pub/Sub with dead-letter handling and Cloud Scheduler for the async backbone, GCS for artifacts, Secret Manager, KMS, per-service deploy pipeline in GitHub Actions.
- Reliability is arithmetic, not a slogan: one multiwindow burn-rate table produces both the Prometheus rules and the in-page evaluation, so alerts and the explanation cannot drift apart.
- Guardrails are checked twice: the deny policy is simulated against forbidden permissions, and the generated programs are inspected to make sure they use what the policy assumes.

## Why it is built this way

- The model only reads the request and writes prose. A value it returns is dropped unless the request actually says it, and no model output is ever pasted into a program.
- The programs come from a small code emitter in TypeScript, and every generated file is parsed and inspected before the change can be proposed. A program that fails a rule blocks the change.
- Cost is checked against the budget before approval, next to the availability target, because the two trade against each other. Each generated stack carries its own monthly budget with forecast and actual thresholds.

## Technical details

TypeScript on Node 22 (`node:http`, no framework), one static page. State is in memory. The generated infrastructure code is Pulumi (`@pulumi/gcp`).

| File in `src/` | What it does |
|---|---|
| `intent.ts` | request to typed intent; model proposal checked against the text, deterministic parser underneath |
| `gates.ts` | region, availability target, budget, customer-private data isolation, forbidden asks, generated-program review |
| `emit.ts` | tiny TypeScript emitter: literals, raw expressions, `new Resource(...)` statements |
| `pulumi.ts` | organization program, per-environment stack programs, stack config, burn-rate rules, preview and apply pipeline |
| `guardrail.ts` | organization policy constraints, IAM deny rules and a simulator for them |
| `review.ts` | parses generated programs with the TypeScript compiler API and checks resource properties |
| `burn.ts` | multiwindow burn-rate alerting (page at 14.4x over 1h and 5m or 6x over 6h and 30m, ticket at 1x over 3d and 6h) |
| `note.ts` | incident note; rejected if it states a number that is not in the computed facts |
| `audit.ts` | approval state machine and hash-chained log |

Model calls go to the shared gateway (`LLM_GATEWAY_URL`). Without it, or if it fails, the parser and a facts-only note are used and the page says so.

```
npm ci
npm test            # build and node:test
npm run eval        # offline eval, non-zero exit on regression
npm start
```

Limits: the generated programs are a skeleton (no VPC connector, no load balancer, no state backend, KMS grants for the Pub/Sub and Storage service agents are omitted, cost figures are a rough floor, not a quote). They are parsed and inspected, but not compiled against the `@pulumi/gcp` types and not applied to a Google Cloud project. The deny-rule simulator handles the permission patterns and location condition used here, not the whole policy language. The eval set is small and hand-written.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
