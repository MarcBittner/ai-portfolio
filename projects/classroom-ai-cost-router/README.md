# Classroom AI cost router

A school platform with several AI tools (lesson planner, rubric builder, family messages, quizzes, a student tutor) pays for every model call. This app answers three questions on one page: which model should serve each tool, what the month will cost, and what to do when back-to-school traffic would blow the budget.

Live: https://classroom-ai-cost-router.demo.tanglement.ai

## Try it (about three minutes)

1. **Spend and routing.** Move the quality floor and watch the model choice and the bill change. Tick the provider outage to see failover.
2. **Back-to-school.** Apply the load. A budget alert names the day the money runs out. Approve the proposed fixes one at a time.
3. **Live request.** Run the family-message sample: the student's name, id, email and phone are removed before the model sees the text. Then try the tutor and jailbreak samples.
4. **District isolation.** Switch district and read the three attempts to cross the boundary.
5. **Evals.** See what the safety guard catches and what it misses.

## Why it is built this way

- **Quality sets the floor, price picks within it.** A cheaper model is only used for a tool when its outputs pass that tool's checks often enough.
- **Code decides, the model writes.** Routing, cost, redaction and pass or fail are ordinary tested code.
- **Student-facing tools are stricter.** Their floor cannot be lowered from the slider, and unsafe requests never reach a model.
- **A person approves changes.** The alert proposes; it does not act.
- **Honest labels.** The page says which kind of model answered, and says so when none did.

All districts, traffic, prices and recorded outputs are made up.

## Technical details

Next.js (App Router), TypeScript, React. Postgres row level security through PGlite, an in-process build of Postgres, so there is no external database; the policy in `lib/db.ts` is plain SQL.

| File | Contents |
|---|---|
| `lib/router.ts` | cheapest eligible model per tool, failover, monthly cost, budget alert, proposals |
| `lib/graders.ts` | per-tool output checks, including reading level |
| `lib/guard.ts` | redaction and block / coach rules applied before any model call |
| `lib/recorded.ts` | synthetic outputs per tool and model size; pass rates are computed from them |
| `lib/eval.ts` | hand-labelled guard cases and per-class gate |
| `lib/db.ts` | schema, policy, isolation probes, usage metering |

Live text comes from an OpenAI-compatible gateway at `LLM_GATEWAY_URL`. Without it the page shows a recorded sample and says so. There is one real model behind the gateway, so the model names in the routing table are simulated tiers.

```bash
npm ci
npm run typecheck && npm test && npm run eval
npm run dev
```

Limits: the guard is pattern based (it misses bare first names and paraphrased jailbreaks, as the eval table shows); a production version would add a named-entity model and a classifier. Cache hit rates and traffic multipliers are assumptions in `lib/catalog.ts`. Approvals live in the browser session.
