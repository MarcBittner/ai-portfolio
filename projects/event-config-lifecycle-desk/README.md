# event-config-lifecycle-desk

The back end of an event-configuration tool for sponsors, in TypeScript on Node with no runtime dependencies. A sponsor creates an event, sets its venue, dates, ticket tiers and fees, puts it on sale, and keeps changing it while tickets sell. The hard part is not the form: it is the rules that make a change safe, and being able to see what happened afterwards.

**Live:** https://event-config-lifecycle-desk.demo.tanglement.ai (made-up sponsors, venues and prices; no sign-in; state is in memory and has a Reset button).

## Try it in three minutes

1. **Publish a draft that breaks a rule.** Metro Hoops night has no refund policy; the answer is 422 with the rule named (`refund-required`).
2. **Fix and publish.** Draft, configured, on sale: a small state machine that re-validates on each step.
3. **Two editors, one event.** The second save carries a stale version and is refused with 409, so nobody silently overwrites a colleague.
4. **Change a live event.** Cutting a tier below tickets already sold is refused. A price move of more than 10% needs a second person: approving your own change fails, approval by `ops-lead` goes through and is written to the history.
5. **Double-book a venue.** Capacity, venue-and-date clashes, on-sale-before-event and fee range are all named rules.
6. **Sell with an idempotency key.** The same key twice sells once.

The Operations panel shows what a team on call would watch: a hash-chained audit trail of every change, structured JSON logs, counters, and two alert rules (rule-rejection rate above 30%, stale-save rate above 20%).

## Design notes

- `src/engine.ts` holds the rules, the lifecycle (`draft`, `configured`, `on_sale`, `closed`, `cancelled`), versioned configs with a field-level diff, optimistic concurrency (`If-Match`), approval for risky live changes, and the audit chain. `src/server.ts` is a thin `node:http` layer. Run locally with `npm start`; `npm test` runs the API tests with the Node test runner.
- The Dockerfile runs typecheck and tests as a build stage, then ships a non-root image.
- Scope: the rules and API of a configuration surface, not a ticketing marketplace. Payments, seat maps and persistence are out of scope here.
