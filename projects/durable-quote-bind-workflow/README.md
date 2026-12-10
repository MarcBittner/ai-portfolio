# Durable quote-to-bind workflow

A small business buys general liability insurance: the quote is priced, the card is charged, the policy is issued and the certificate is emailed. This demo runs that bind two ways against the same simulated payment processor and policy system. One is the chain of events many platforms start with. The other is one durable workflow that writes each step to a journal, sends idempotency keys and refunds when it has to. It then holds AI-written changes to the workflow to the same failures.

**Live demo:** https://durable-quote-bind-workflow.demo.tanglement.ai (all businesses and money are made up)

## Try it (about three minutes)

1. **Ask for a quote in plain words.** The box is pre-filled with a cleaning business in Austin. A model reads it into business type, state, revenue and term. Code checks each field against the text, and prices it. Try **State not offered** to see code decline it.
2. **Break the bind.** The page opens on **Worker crashes after charging**. The event chain charges the card twice. The durable workflow resumes from its journal, sends the same key, gets the original charge back and finishes once. Then try **Agent sends the bind twice**, **Charge reply lost** and **Policy system rejects the bind** (the workflow refunds; the chain keeps the money and issues nothing).
3. **Gate AI-written changes.** Four changes written the way a coding agent proposes them. Three sound reasonable and are wrong: a fresh UUID per call, retrying every error, replacing the refund with a dead-letter list. The gate replays every failure against each change and blocks those three. The fourth ships. A model adds a labelled review; the verdict and its reason come from the replay.
4. **Cut over in increments.** Send 0, 10, 50 or 100% of twenty mixed binds to the workflow. Routing is by a hash of the idempotency key, so a retried request lands on the path it started on. Rolling back is setting the share to 0.
5. **Bind from an AI agent over MCP.** Call `bind_policy` twice with one key: one workflow, one charge.

## Why it is built this way

- **One owner for the whole bind.** In the event chain each service does its part and hands off, and no one knows where a bind is. The workflow owns the state, so the journal answers "where is it" and "what is left".
- **Every side effect has a key.** The key is the workflow's idempotency key plus the step name, so a retry after a timeout or a crash gets the first result back instead of acting again.
- **Retry what is temporary, stop on what is not.** A 503 is retried with growing waits. A declined card is not.
- **Undo, don't strand.** If the policy system refuses after the card was charged, the workflow refunds.
- **AI-written code meets the same bar.** The gate is the same failure replay a person's change would face.
- **The model reads; code decides.** The model reads the request and explains verdicts. Prices, declines and gate verdicts come from tested code. If no model answers, the page says so and uses keyword rules.

## Run it

Needs Node 22.18 or later.

```bash
cd projects/durable-quote-bind-workflow
npm install
npm start        # http://localhost:8080
npm test
npm run eval     # every failure on both paths
```

## Technical details

**Stack:** TypeScript on Node 22 (no web framework, types stripped at run time), PostgreSQL via [PGlite](https://pglite.dev/) in the process, Docker.

| File | What it does |
|---|---|
| `src/workflow.ts` | The durable engine: lease-based claim (`FOR UPDATE SKIP LOCKED`), a journal row per finished step, replay on resume, backoff capped at 16 s, five attempts, refund on a failed issue. |
| `src/legacy.ts` | The event chain: four consumers on an at-least-once bus with a visibility timeout and a dead-letter state. |
| `src/providers.ts` | Simulated processor, policy system and mailer. Each honours an idempotency key and can be told to fail. |
| `src/scenarios.ts` | Seven failures, each with the expected charges, refunds, policies and certificates. |
| `src/gate.ts` | Four proposed changes as workflow settings; replays every scenario against each. |
| `src/intake.ts` | Plain-language intake: keyword rules, model reading, field-by-field checks against the text. |
| `src/cutover.ts` | Percentage routing by hash of the idempotency key. |
| `src/mcp.ts` | MCP over HTTP (JSON-RPC): `get_quote`, `bind_policy` (key required), `get_workflow`. |

Endpoints: `GET /health`, `GET /api/scenarios`, `GET /api/eval`, `GET /api/changes`, `POST /api/intake`, `POST /api/run`, `POST /api/gate`, `POST /api/cutover`, `POST /mcp`. Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint.

The journal-and-key pattern is what durable execution engines (Temporal, Restate, AWS Step Functions) provide; it is written out by hand here so each part is visible and testable. Exactly-once effects still depend on the processor and policy system honouring the key; where one does not, the step has to look the result up before acting again.

Limits: the database is in memory and holds one visitor's run at a time, time is simulated so retries run instantly, there is one worker, and the four gated changes are fixed samples, not generated live. Premiums come from a made-up rating table.
