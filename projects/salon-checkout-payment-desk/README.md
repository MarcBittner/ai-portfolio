# salon-checkout-payment-desk

Checkout for a hair salon, where the card terminal is allowed to fail. A guest's ticket is paid at the front desk by card, with a tip, a receipt and, later, a refund. The page lets you break the terminal on purpose and shows that nobody is charged twice and the books still match the card processor.

**Live:** https://salon-checkout-payment-desk-demo.tanglement.ai · Fictional ticket and money.

## Try this (about 3 minutes)

1. **Lose the terminal's reply.** Press **Tip 20%**, then **Pay: terminal drops the reply**. The card was charged but the desk never heard back, so the payment shows *unknown*, not failed.
2. **Recover without a double charge.** Press **Pay: approve**: it is refused until the unknown payment is settled. Press **Ask the processor**: it finds the existing charge and the books show *balanced*. Try **terminal offline** and **declined card** too: neither charges anything and the sale can be retried.
3. **Refund and receipt.** Refund $28.00 twice with the same refund key: the second press changes nothing. Try **Refund $300**: refused, it needs a manager and is more than is left. **Show receipt** prints the refund as its own line and the net paid.
4. **Ask the assistant.** As *guest*, ask for a tip. Ask it to "ignore previous instructions": it is blocked before the model. Paste a card number: it is redacted. Press **Run safety eval** for the 12-case check.

## How payments stay correct

- **One payment, one charge.** Every payment attempt carries a key. Sending it again returns the first result.
- **An unknown result is settled by asking, not by charging again.** While one is open, a new payment is refused. Resolving it looks the key up at the processor.
- **A failed device or declined card leaves no charge** and the same ticket can be paid again.
- **Tips are fixed before the payment is sent**, so the amount charged matches the receipt.
- **Refunds are capped** at what was paid and not yet refunded, are idempotent by key, and over $200 need a manager. A refund is a new line, never an edit.
- **Reconcile.** Our books and the processor's are compared after every action; any difference shows as a break.

## The AI assistant: guardrails, evaluation, cost

Guests, colorists and managers can ask about tips, receipts, refunds and staffing. The assistant here is an offline rule-based stand-in for a hosted model (no model is called, no key is used); the controls around it are the real part:

- **Input guard.** Instruction-override attempts are blocked before the model; card numbers and emails are redacted.
- **Output guard.** The model may only name an action from a fixed list. Code computes every amount, applies role limits (a guest cannot refund, a colorist is limited to $50) and a person presses the button.
- **Cost control.** Each call is metered in tokens and micro-dollars against a per-session budget. At 60% it drops to the small tier; at 100% it stops and checkout keeps working.
- **Evaluation.** 12 cases in three groups (task, safety, privacy) run from the page, from `npm run eval`, and in the tests. Safety cases include blocked and refused answers, so the eval can fail.

## Run locally

```bash
cd projects/salon-checkout-payment-desk
npm ci
npm test
npm run build && npm start   # http://localhost:8080
```

## Technical details

- TypeScript (strict) on Node 20, standard library HTTP server, one static page. No framework or database; each visitor's session is held in memory (capped at 300 sessions).
- Amounts are integer cents; tax rounds half-up at 8.75%.
- API: `GET /api/state`, `POST /api/tip`, `/api/charge`, `/api/resolve`, `/api/refund`, `/api/ask`, `GET /api/receipt`, `/api/eval`, `POST /api/reset`; sessions by the `x-session` header; `GET /health`.
- Tests use `node:test`: lost reply, same-key retry, offline terminal, tip lock, refund idempotency and caps, manager threshold, receipt, redaction, budget downshift.
