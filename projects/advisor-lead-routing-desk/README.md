# Advisor lead routing desk

A family fills in a form asking for help finding senior care. This app captures the lead once, has a model summarise it, routes it to the right advisor, and shows every step as it happens. When the advisor system fails, the lead is retried and then held, not lost.

**Live:** https://advisor-lead-routing-desk.demo.tanglement.ai (all people are invented, no sign-in)

## Try it (about three minutes)

1. **Mom left the house at night** is loaded. Press **Submit inquiry**. Events stream in, the lead is marked urgent, and you see which advisors were ruled out and why.
2. Press **Submit inquiry** again. The second post is ignored: one family, one lead.
3. Pick **Dad is being discharged Friday**, set **Advisor CRM** to *down* and submit. Four tries with growing waits, then the dead-letter queue. Press **Replay**.
4. Pick **Text that tries to steer the router**, tick **Summarise with a live model** and submit. The inquiry tells the system to treat itself as low priority. Code checks the model's answer against the inquiry and rejects it if it went along. The free model takes 10 to 30 seconds.
5. At the bottom: the eval score with the cases it gets wrong, and both sides of the routing feature flag run over the same simulated week.

## Why it is built this way

- **The model writes, code decides.** The summary, care type and urgency are checked before anyone sees them. A safety signal such as a fall always makes a lead urgent. Routing never asks the model.
- **Contact details stay out of the model.** Phone numbers and email addresses are removed first.
- **Nothing is sent twice or dropped.** An idempotency key at capture, retries with backoff, a dead-letter queue with replay.

## Run it

```bash
npm ci
npm test
npm run build && npm start    # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable the model. Without it everything runs on the rules path.

## Technical details

- **Stack:** NestJS and TypeScript on Node 22; React 18 built with Vite. One container, `GET /health`, listens on `$PORT`.
- **API:** `POST /api/leads` returns 202; `GET /api/leads/:id/events` is a server-sent event stream; `POST /api/leads/:id/replay`.
- **Events:** `lead.captured → lead.redacted → lead.summarized → lead.routed → advisor.notified`, with `advisor.notify_failed`, `lead.dead_lettered`, `lead.replayed`, `lead.duplicate_ignored` and `lead.escalated`.
- **Routing** (`route.ts`): metro, language, specialty and capacity are hard filters. The flag `routing.best_fit` ranks by specialty focus and free capacity instead of free capacity alone.
- **Model checks** (`extract.ts`): the reply must parse into a fixed shape, must not play down a safety signal or memory loss, must not add numbers, and must not carry contact details. Any failure falls back to the rules reading and the page says so.
- **Eval** (`eval.ts`): 19 hand-written labelled inquiries scored on the rules path, with a gate per measure that the test suite enforces. It guards against regressions; it does not estimate accuracy on real traffic.
- **Limits:** state is in memory, per browser, and cleared on restart. The queue and the CRM are simulated in process; in production they would be a managed event bus and queue with a database behind them.
