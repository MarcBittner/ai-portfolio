# channel-stock-drift-agent

An online seller keeps one stock count in a warehouse and shows it on a webstore, two marketplaces and an accounting ledger. Over a day those numbers drift apart: a marketplace refuses updates during a rush, an order notification never arrives, another arrives twice, a seller types a new count by hand. Someone then spends the morning working out which number is right and why.

This demo is the first pass of that job. It replays a synthetic day, finds every place where a channel disagrees with the true count, says why in plain words, and proposes a repair. Nothing is applied until you approve it.

**Live:** https://channel-stock-drift-agent.demo.tanglement.ai

## Try it (about three minutes)

1. Open the page. *Flash sale: Marketplace B rate-limits the updates* is already selected. Press **Run the day**.
2. The counts table shows one red cell: Marketplace B still shows 10 posters when 5 are left. Its API refused the updates and the retries ran out. Press **Explain** to read the cause, then **Approve repair**. The cell turns green and the audit log records the change.
3. Reset, pick *A webhook is lost, another arrives twice*, and run. Two findings with different causes: one order never reached the master ledger, one order was counted twice. Each repair also fixes the channels that had followed the wrong master number.
4. Pick *Two channels sell the last units*. The agent reports the shortfall and offers no repair, because cancelling or back-ordering a customer's order is a person's call.
5. Pick *Sellers change counts by hand*. One note is plain ("edited manually"); code reads it. The other note ("sells by the carton") is wording the rules do not know, so the model is asked, and the page shows which model tier answered. If the model is off or fails, the agent says it abstained.
6. Open **Eval** for the per-fault table: every injected fault, found and classified correctly, with no wrong answers.

## Why it is built this way

- **Code decides, the model explains.** The true count is stock minus every real order. Master ledger, channel counts, retry log and order list are compared by tested code, which also builds each repair. The model writes one sentence per finding and reads free-text channel notes. Its sentence is thrown away if it states a number that is not in the evidence, and a note classification is accepted only if it is one of the allowed causes.
- **The sync is idempotent on purpose.** Every update sets an absolute count rather than adding or subtracting, retries on a fixed schedule, and gives up cleanly. A failure leaves a stale value that reconciliation can find, never a half-applied delta.
- **Duplicates are told apart from losses.** Webhooks are deduplicated by event id, which is what most integrations do. A retry carrying a new event id for the same order still gets through, and the reconciler catches it by order id.
- **Abstaining is a feature.** Overselling, pack-size mismatches and unexplained differences are escalated with the evidence. Pushing the number anyway would hide the problem.
- **Honest labels.** The page shows the model tier that answered. With no gateway configured it runs entirely on fixed templates and says so.

## Run it

```
npm ci
npm test        # builds, then runs the node test runner
npm run eval    # per-fault table and the regression gate
PORT=8080 LLM_GATEWAY_URL=<gateway> npm start
```

## Technical details

- **Stack:** TypeScript (strict) on Node 20, built-in `http` server and test runner, no runtime dependencies, static single-page UI.
- **Simulation (`src/sim.ts`):** four channels, a master ledger fed by webhook deliveries (deduplicated by event id), absolute-count pushes with retries at 0, 1, 3 and 7 simulated seconds, outage windows that return 429, optional hand edits with an activity note. The true count is `initial - sum(distinct orders)`.
- **Reconciler (`src/reconcile.ts`):** pure function from a world to findings. Master too high: missing orders must sum to the gap. Master too low: repeated order ids must sum to the gap. Otherwise the finding is `unexplained` and escalated. Channel drift that merely follows a wrong master is folded into the master finding as repushes.
- **Model use (`src/explain.ts`):** calls go through the shared gateway (`LLM_GATEWAY_URL`, `max_tokens` 60, temperature 0). Number check: every digit run in the answer must appear in the facts or evidence.
- **Pipeline (`src/pipeline.ts`):** per-session state, propose, approve or reject, apply, then reconcile again to prove the drift is gone; a repair that does not clear its finding is an error.
- **Eval (`src/eval.ts`):** 9 fault classes x 12 seeds, expected findings exactly equal to the injected fault, automatic repairs must converge. Gate in `eval-baseline.json`. Offline and deterministic.
- **Not covered:** real marketplace APIs, auth, rate-limit headers, partial order edits and returns. The adapters are simulated.
- **Deploy:** one container, 192 MB, `GET /health`, listens on `$PORT`.
