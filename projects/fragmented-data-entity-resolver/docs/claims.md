# Claims

- "The model only proposes." | lib/service.ts:53 | live demo: Ask AI, then the pair stayed open until Approve merge
- "A merge answer is held to the match card." | lib/engine/ai.ts:9 | read validate(); npm test
- "If it cites no agreeing field, or cites a known field that does not agree, it becomes unsure." | lib/engine/ai.ts:9 | read
- "Rules settle the clear pairs." | lib/engine/engine.ts:58 | npm run eval
- "On the invented data the rules link 58 of 72 true college pairs with no wrong link." | lib/engine/evaluate.ts:21 | npm run eval: sports rules only P=1.000 R=0.806; live Accuracy tab 58/0/14
- "The customer matching code compares tokens." | lib/engine/engine.ts:74 | read compare(order[i], order[j])
- "A fallback is labelled." | lib/engine/ai.ts:37 | live demo showed "Answered by: Claude Opus 5.5"; fallbacks covered by npm test
- "Data: 113 athlete records and 134 customer records." | seed/seed.json:1 | live /api/run
- "Customer blocking leaves 528 of 8911 possible pairs to compare." | lib/engine/customer.ts:51 | live /api/run?d=customer
- "Reviewer score: the third accuracy row assumes a reviewer who is right on each queued pair." | lib/engine/evaluate.ts:26 | read predict()

## Not run

- `npm run dev` and the migrations: no Supabase here. The Try it steps were done on the live address.
- The row-level security isolation script.

## Unsure

- none

## Pictures

- pending
