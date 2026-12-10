# chat-delivery-ordering-lab

A message sent once shows up twice. A reply lands above the question. The unread badge will not clear. This is a small chat backend in TypeScript and Postgres that shows each of those happening, and the few lines that stop each one.

**Live demo:** https://chat-delivery-ordering-lab.demo.tanglement.ai (made-up people, no sign-in)

![The same conversation through a naive backend and a guarded one](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on a bad night: lost replies, shuffled delivery, a phone in a tunnel, a wrong clock and a late read receipt. The left phone is a naive backend and breaks all five promises. The right one gets the same faults and keeps them all.
2. Open **What happened, step by step** under each phone to see where they part ways.
3. Pick one fault at a time from the list to see which promise it breaks.
4. Under **Triage a member complaint**, pick a complaint. A model names the likely cause; code says whether the naive backend actually showed that fault, and warns when keyword rules would have named a different one.
5. Press **Run EXPLAIN ANALYZE** to load one page of chat history out of 60,000 messages with and without the index.

## Why it is built this way

| What goes wrong | What stops it |
|---|---|
| A retry saves the message twice | A unique key on (conversation, sender, client message id); the retry gets the first message back |
| Replies appear out of order | The server numbers messages per conversation; phone clocks are never used for order |
| A dropped delivery is never noticed | A gap in the numbers makes the client fetch everything after the last one it has |
| The unread badge comes back | Read position is one number per member that only moves forward |
| The phone buzzes for nothing | Push only if the member is not connected, has not read it and has not been pushed already |

The model never changes data. It returns one word, and code checks whether the run shows that fault. A small model can name the wrong one, which is why the page compares it with the rules. If the model is unavailable, keyword rules answer and the page says so.

## Run it

```sh
docker build -t chat-lab . && docker run -p 8080:8080 chat-lab
```

Or with Node 22.18 or later: `npm ci && npm start`.

## What this is not

The network, phones and push service are simulated in one process. There is no WebSocket layer, no fan-out across servers and no group chat. The database is Postgres compiled to WebAssembly, which runs one query at a time, so the demo shows the schema and the locking order, not behaviour under real concurrent load.

## Technical details

- Node 22 running TypeScript directly, `node:http`, one dependency (`@electric-sql/pglite`).
- `src/chat.ts`: `send` runs in a transaction that first updates the conversation row, so the row lock serialises senders; sequence numbers are gapless and a concurrent retry cannot slip past the key check. `markRead` is an upsert with `greatest()`.
- `src/sim.ts`: seeded network faults and five invariants checked from the database and the receiving device.
- `src/evaluate.ts`: `npm run eval` runs 200 random fault mixes through both backends. It fails if a guarded run breaks an invariant, or if an invariant never fails without the guards (a check that cannot fail proves nothing).
- `src/queryplan.ts`: composite index `(conversation_id, seq desc)` against a sequential scan; plans are Postgres output.
- `src/triage.ts`: complaint classification through an OpenAI-compatible endpoint set by `LLM_GATEWAY_URL`.
- Endpoints: `/health`, `/metrics`, `/api/scenarios`, `/api/run`, `/api/triage`, `/api/query-plan`, `/api/eval`.
- Tests: `npm run typecheck && npm test`.
