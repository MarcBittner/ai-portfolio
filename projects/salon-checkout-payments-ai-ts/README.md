# Salon checkout and payments desk

A small TypeScript and React app that shows how a salon front desk can take card-present payments that stay right when things break, and how AI helpers for guests, colorists and managers can be kept honest and cheap.

## What you can try

1. Choose "Reader times out after the card was charged" and press **Charge**. The payment shows *unknown*, because the card reader never heard back.
2. Press **Charge** again with the same key. Nothing new is charged. Press **Check processor**: it confirms exactly one capture.
3. Open the **Receipt**, take a partial **Refund**, and read the books line. Register and processor must differ by $0.00.
4. Try "Network is down": small tickets are approved on the device and queued, large ones are refused with nothing charged. **Restore network** sends the queue.
5. Ask the AI helpers a question. Try the sample that says "ignore previous instructions". Then **Run eval**.

## How it works

- Every charge and refund carries an idempotency key, so a retry after a timeout can never double charge or double refund.
- An unknown result is never guessed. It stays unknown until the processor is asked.
- Offline approval has a limit; over it the app refuses instead of risking a loss.
- AI answers pass an input check (card numbers, emails and phones removed, override attempts blocked), then an output check (every number, time and shade must come from facts the app computed, no promises like "guaranteed", the patch-test line is required). A failed check falls back to a plain rule-based answer and says so.
- Cost controls: a token budget per session, an answer cache, and the rules fallback once the budget is spent.
- The eval suite replays fixed good and bad model replies through the same checks.

## Technical details

- Node.js 22, TypeScript (strict), no runtime dependencies; React 18 front end bundled with esbuild.
- `src/payments.ts` register and processor books, `src/ai.ts` guardrails, budget, cache and eval, `src/gateway.ts` shared LLM gateway client (`LLM_GATEWAY_URL`), `src/app.ts` HTTP routes.
- State is in memory and resets on restart. The processor is simulated; amounts are integer cents.
- Tests: `npm test` (payments invariants, guardrails, HTTP flow). Container listens on `$PORT`, `GET /health`.
