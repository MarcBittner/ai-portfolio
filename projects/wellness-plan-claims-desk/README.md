# wellness-plan-claims-desk

Veterinary clinics sell monthly wellness plans: a bundle of yearly benefits (exams, vaccines, a dental cleaning) plus a discount on everything else. After each visit the clinic sends an invoice, and the plan provider has to decide, line by line, what the plan pays and what the pet owner pays. The invoice text is whatever the clinic's software printed: "Annual PE", "4DX snap", "Dental prophy w/ 2 extractions".

This demo shows that claims desk. A model helps map messy invoice lines to plan benefits. Code decides every dollar. Staff approve before anything is posted, and posting twice never spends a benefit twice. All pets, plans and prices are invented.

**Live:** https://wellness-plan-claims-desk.demo.tanglement.ai

## Try it (about three minutes)

1. Open the page and pick *Cat annual with messy invoice text*, then press **Run claim**. Rules map four lines. Two lines, "Cardiac eval" and a dental cleaning that includes extractions, are held for staff and billed at list price until someone confirms them.
2. Press **Ask the model to map the held lines**. The model may only answer with a catalog code; anything else is rejected, and its answer is labelled with the tier that produced it (a small fallback model says so).
3. Read the proposals. A small model is often wrong (it may call a cardiac exam a wellness exam); that is why nothing posts on its word. Change any code, then press **Approve and post**. Press it again: the ledger recognises the claim and reports it as already posted.
4. Pick *Plan paused for non-payment*: the payment is past the 10 day grace, so code removes all coverage. Pick *Payment late, limit already used*: coverage continues in grace, and the second rabies vaccine gets only the plan discount.
5. In the evaluation table press **Check gate** on each version. The keyword version maps "Rabies titer" to the rabies vaccine and is blocked for granting coverage in error.

## Why it is built this way

- **The model never touches money.** It proposes one catalog code for one line. Amounts, limits, grace and discounts come from a small, tested function in integer cents.
- **A model answer is a proposal.** It is checked against the catalog, and against the rule candidates when the rules saw an ambiguity. The server refuses to post a line that differs from the rules unless staff confirmed it.
- **Wrong coverage costs more than a slow review.** An unmapped line is billed at list price until confirmed, so uncertainty never gives away money. The evaluation gate counts coverage granted in error in dollars, not just accuracy.
- **Posting is idempotent.** The claim id is a hash of member and final codes, so a retry or a double click cannot spend a benefit twice.
- **Zero runtime dependencies.** Node's built-in HTTP server and test runner, plain browser JavaScript, state in memory per session.

## Technical details

- Stack: TypeScript on Node 20 (strict), no framework, no database; PostgreSQL would hold the ledger and claim table in production (unique key on claim id gives the same idempotency).
- `src/classify.ts` phrase rules; `src/adjudicate.ts` coverage, allowance, limit, grace; `src/ledger.ts` idempotent posting; `src/llm.ts` shared gateway client (`LLM_GATEWAY_URL`, `max_tokens` 20, temperature 0); `src/eval.ts` labelled set and gate.
- Invariants tested: plan + discount + owner always equals gross, no negative amounts, usage never passes a limit, posting twice changes nothing.
- Evaluation: 34 labelled lines; `npm run eval` prints per-version counts and gate results, exits non-zero if production fails its own gate. Gate: no coverage granted in error, at most 30% of lines held for staff, at least as many correct as production.
- Without `LLM_GATEWAY_URL` the model button is disabled and everything else works offline.
- Run: `npm ci && npm test && npm run eval && npm run build && npm start` (port from `$PORT`, default 8080). Container: `docker build -t wpcd . && docker run -p 8080:8080 wpcd`; `GET /health` returns 200.
