# collector-vehicle-quote-to-purchase

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![demo](https://img.shields.io/badge/demo-live-43c98a)](https://collector-vehicle-quote-to-purchase-demo.tanglement.ai)
[![Next.js](https://img.shields.io/badge/Next.js-15-000?logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=000)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-blue)](https://www.typescriptlang.org/)

**Live demo:** https://collector-vehicle-quote-to-purchase-demo.tanglement.ai (synthetic vehicles, people and policies; no real insurance is quoted, sold or bound)

A customer-facing sales flow for collector-vehicle insurance, built the way a Digital Sales team describes its work: **quote, application and purchase** web apps in TypeScript, React and Next.js over REST and GraphQL APIs. The other two tabs hold the engineering manager's side of the same service: a **change readiness review** of code quality, operational readiness, observability, security (OAuth2/OIDC, CSRF, encryption) and container deployment, and a **team health and quarterly plan** covering hiring, onboarding, coaching cadence, on-call load and a capacity split that protects learning time and technical improvements.

## What it shows

- **Quote.** Premiums are computed in code from published factors (vehicle class, agreed value, annual mileage, garaging, driver age and experience, record, prior insurance, liability limits, deductible, a minimum-premium floor and a flat policy fee). Every step is shown with its multiplier and running premium, and the same engine is served by `POST /api/quote` and the GraphQL `quote` query.
- **Application and identity.** A simulated OpenID Connect authorization-code flow with PKCE (S256): authorization code, token exchange with `code_verifier`, then a signed ID token whose algorithm, signature, issuer, audience, expiry and issued-at time are all checked. The application POST then re-verifies that token, matches the verified email to the applicant and recomputes the premium on the server; a price sent by the browser is never trusted. The rate is locked for 30 days.
- **Purchase.** Binding needs a one-time CSRF token from `/api/purchase/challenge`, an idempotency key (a retry returns the same policy, never a second one), consent and a typed signature that must match the applicant's name. It returns a policy number, a payment schedule that sums exactly to the total, and an entry in a hash-chained audit log. Customer email is stored masked. The same policy is readable through GraphQL (`policy(policyNumber)`).
- **Change readiness review.** 27 rules across five areas: code quality (tests, coverage, change size, independent reviewer, lint, feature flag, docs), operational readiness (rollback plan, runbook, on-call, probes, error budget), observability (structured logs, quote-latency and purchase-error metrics, traces, alert threshold, PII redaction), security (OIDC with PKCE, 15-minute token lifetime, CSRF, TLS, encryption at rest, no critical vulnerabilities) and container deployment (pinned image tag, resource limits, canary of at least 5%, automatic rollback). The verdict is BLOCK, NEEDS-INFO or SHIP, decided by code. A missing fact asks for evidence instead of guessing.
- **Team health and quarterly plan.** 14 rules: capacity allocated 95-100%, learning and development and technical/process improvements each at least 10%, new feature load at most 70%, quarterly goals inside 85% of capacity, hiring panel for open roles, onboarding ramp within target, 1:1 cadence, growth plans for at least 80% of the team, team-health score, on-call pages per engineer, focus time, meeting load and manager span. The verdict is ON-TRACK, REVISE or NEEDS-INFO.
- **Model narration, guarded.** On a blocked readiness case the failing rules can be sent to a shared language model for a two-sentence explanation. The page labels which tier answered, and a reply that cites a rule that did not fail (or invents a code) is rejected; the deterministic template is shown instead.

## Try it (about three minutes)

1. Open the page. A quote for a 1969 Chevrolet Camaro SS is already computed and the applicant is pre-filled; the two manager checks have run on their default cases.
2. Press the guided buttons in order: **1. Quote a 1994 Porsche 911** ($671.91), **2. Verify identity (OIDC)** (claims and every check listed), **3. Submit application** (application id and rate lock), **4. Sign and bind policy** (policy number, payments, audit trail), **5. Query the policy via GraphQL** (the same record through `/api/graphql`).
3. **6. Readiness: no rollback plan (+ model)** opens the readiness tab, blocks the change on `OPS-01` and asks the shared model to explain it; the source line says whether the model answered, was rejected or is unreachable.
4. **7. Team plan: over-allocated quarter** opens the team tab and asks for a revision.
5. On either tab, press the other preset buttons or edit one number in the JSON box and press "Run the check" to watch the verdict change.

## Why it is built this way

- **Code decides, the model narrates.** Verdicts, premiums, token checks and payment schedules are pure functions with tests. The model only explains failing rules, and its text is checked before it is shown.
- **Security is in the flow, not a slide.** PKCE is verified against the stored challenge, the ID token is verified twice and checked against the applicant's email, the purchase POST is CSRF-protected and idempotent, and the policy record keeps a masked email and a hash-chained audit trail.
- **Missing data is a result.** Unmeasured coverage, token lifetime or team health gives NEEDS-INFO, not a pass.
- **The manager's view is the same service.** The readiness rules name the practices the customer flow follows (tests, probes, metrics, CSRF, pinned containers, canary), so the two halves of the page describe one team.

## Run locally

```bash
cd projects/collector-vehicle-quote-to-purchase
npm ci
npm run dev        # http://localhost:3000
npm run typecheck
npm test
npm run build && node .next/standalone/server.js
```

Optional: set `LLM_GATEWAY_URL` to an OpenAI-compatible chat-completions endpoint to enable the model explanation. Without it the template is used and labelled "no model configured".

---

## Technical details

**Stack.** TypeScript (strict), Next.js 15 App Router (route handlers are the REST API), React 19, GraphQL 16 (`buildSchema` + `graphql`), Jest with SWC. One container (Next standalone output, Node 22), listens on `$PORT`, health at `GET /health`. No database: state is in memory and resets on restart.

**Layout.** `lib/` has no framework imports: `vehicles.ts` (catalog and class base rates), `quote.ts` (integer-cent premium engine and validation), `identity.ts` (simulated OIDC provider, HS256 JWT sign/verify, PKCE S256), `application.ts` (applicant validation, server-side re-quote, identity-to-applicant email match), `purchase.ts` (CSRF challenge, idempotency keys, payment schedule, policy record), `store.ts` (process-wide store and hash-chained audit log), `graphql.ts` (schema and resolvers over the same engines), `readiness.ts` (27 rules), `team.ts` (14 rules), `narrate.ts` (gateway call, citation check, template fallback), `cases.ts` (presets). `app/api/*/route.ts` are thin handlers; `app/workbench.tsx` is the client.

**Money.** Premiums are computed in integer cents with per-mille multipliers: `floor((cents * perMille + 500) / 1000)` at each step, so the itemised table always adds up to the total. The payment schedule for 6 monthly payments puts the rounding remainder in the first instalment and sums back to the exact total.

**Identity.** The OpenID Provider is simulated in process: a fixed demo-only signing key derived from a label (nothing secret exists behind it), issuer `https://identity.demo.invalid/oidc`, audience `collector-quote-web`, 5-minute tokens. `verifyIdToken` reports each check separately (alg, signature with a constant-time compare, issuer, audience, expiry, issued-at). Nothing real is contacted.

**GraphQL schema.** `Query { vehicles, quote(input: QuoteInput!), policies, policy(policyNumber) }`; types `Vehicle`, `Quote` with `steps: [PremiumStep!]!`, `Policy` with `payments` and `audit`. `POST /api/graphql` takes `{ query, variables }`.

**Model narration.** `POST /api/readiness/explain` runs the rules, then sends only the failing and missing rules to `{LLM_GATEWAY_URL}/v1/chat/completions` (max 160 tokens, `x-visitor-id` passed through). Every rule-like code in the reply must belong to the failing or missing set; otherwise the reply is rejected and the template is shown. HTTP 429, an offline tier or an unreachable gateway also fall back to the template, with the reason in the source line.

**Tests.** 38 Jest cases in `tests/`: quote arithmetic and floor, PKCE test vector and JWT tamper/expiry, application and identity errors, bind rules (CSRF, idempotency replay, consent, signature, plan), payment schedules and month-end dates, audit chain, readiness and team rule verdicts, narration acceptance/rejection/fallbacks, and GraphQL queries. Run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

**Limits.** Synthetic data only; the identity provider and payment are simulated; policies and the audit log live in memory per process; the readiness and team rules are a demonstration bar, not a standard.
