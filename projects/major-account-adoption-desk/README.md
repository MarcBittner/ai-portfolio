# major-account-adoption-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://major-account-adoption-desk-demo.tanglement.dev

![portfolio scorecard of five major accounts](docs/screenshot.png)

The person who leads go-to-market for a developer platform's largest accounts has to know which account is slipping, what is stopping each workload from reaching production, and what multi-year commit is safe to sign. This desk answers those on one page, from usage and blockers, and collects what Product needs to hear. All accounts, people, figures and prices are invented.

## Try it

1. Read the **Portfolio scorecard**, then press **Atlas Cloudworks**. Its plan lists each target workload, what it competes with, and the blocker on it.
2. On the row **Per-tenant customer code**, press **Mark cleared**. The blocker leaves the next best actions, and **yearly potential blocked** at the top goes down.
3. Under **Structure the commit**, type `5000000` into **Average yearly commit ($)**. The deal reads **Over-committed** and lists who must approve it.
4. Press **Use suggested commit** to get a commit the forecast covers.
5. Press **Draft opening with AI** for the first paragraph of an executive business review. The line under it says where the text came from. **Reset** restores the sample data.

## Why it is built this way

- Health, next actions and the forecast are calculated from monthly usage, pipeline stage and blockers. Nobody types a status in, so the scorecard cannot disagree with the account.
- The forecast counts an early workload at a fraction of its full spend, and a blocked one at less again. A commit is then tested year by year against it.
- A language model may word the review opening, and code checks it: every figure must appear in the account facts, the account must be named, and no promises. A draft that fails, or a model that is down, gives a standard opening and the reason.
- The server keeps no state. Your browser sends the blockers you have cleared, so visitors never see each other's changes.

## Technical details

- TypeScript throughout. A [Hono](https://hono.dev) API on Node 22, React 18 front end built with Vite.
- `src/rules.ts` holds scorecard, actions, forecast, deal and product-signal logic. `src/brief.ts` holds the model call and its checks.
- Tests (Vitest) cover those rules, the draft check, the fallback and the API. CI type-checks, tests and builds.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the standard opening is used.
- Not included: sign-in, saved edits, CRM or billing data feeds, real price lists.

```sh
docker build -t major-account-adoption-desk . && docker run -p 8080:8080 major-account-adoption-desk
```
