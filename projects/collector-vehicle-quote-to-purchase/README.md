# collector-vehicle-quote-to-purchase

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://collector-vehicle-quote-to-purchase-demo.tanglement.ai

![a collector car quote with each rating factor and the running premium](docs/screenshot.png)

Insuring a collector car online means getting a price, proving who you are, applying and buying, and every step has to be right. This demo does that whole journey, then shows how the team's manager decides whether a change is safe to ship and whether next quarter's plan fits. All vehicles, people and policies are invented, and no insurance is sold.

## Try it
1. Press **1. Quote a 1994 Porsche 911**. The page shows $671.91 due today and every factor that made the price.
2. Press **2. Verify identity (OIDC)**, then **3. Submit application**. You see each token check pass, then an application number with the rate locked for 30 days.
3. Press **4. Sign and bind policy**, then **5. Query the policy via GraphQL**. You get a policy number, the payment schedule and audit trail, then the same record as JSON.
4. Press **6. Readiness: no rollback plan (+ model)**. The change is blocked on rule `OPS-01`. A line under the verdict says whether the explanation came from the model or the built-in template.
5. Press **7. Team plan: over-allocated quarter**. The verdict is **REVISE**: 115% of capacity is allocated.

## Why it is built this way
- Premiums, token checks, verdicts and payment schedules are plain functions with tests. The model only explains failed rules, and a reply that cites a rule that did not fail is thrown away.
- The server never trusts a price sent by the browser. It checks the identity token again and recalculates the premium.
- Buying needs a one-time token and a retry key, so pressing twice cannot create two policies.
- A missing fact gives **NEEDS-INFO**, not a pass.

## Technical details
- TypeScript, Next.js 15 and React 19. REST and GraphQL serve the same quote engine. Money is computed in integer cents.
- `lib/` has no framework imports: quote, identity, application, purchase, readiness and team rules, model narration. `app/api/` holds thin route handlers.
- The identity provider (authorization code with PKCE) and the payment are simulated. Policies and the audit log live in memory and reset on restart.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Tests: Jest on quote arithmetic, identity, purchase rules, the two rule sets and GraphQL, run in CI.
- Not included: a database, a real identity provider, real payments.

```sh
docker build -t collector-vehicle-quote-to-purchase . && docker run -p 8080:8080 collector-vehicle-quote-to-purchase
```
