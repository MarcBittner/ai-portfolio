# deposition-errata-desk

After a deposition the witness reads the transcript and may ask for corrections. This desk files each one against a page and line, classes it as a typo or a substantive change, lets the attorney accept or reject it, keeps the original wording intact, and locks the record when the transcript is certified.

**Live:** https://deposition-errata-desk.demo.tanglement.ai · all names, cases and transcripts are made up.

## Try this (about three minutes)

1. Open **M. Okafor**. Click line **15:1** (the misspelled "recieved"), set it right and press *File this change*. It is filed as a **typo**.
2. Click **14:4** ("About 4:30") and change it to 2:30 without a reason. The database refuses it: a change that alters meaning needs a stated reason. Add one and file it: now **substantive**.
3. Click **14:6** ("No, I did not inspect it") and try to turn it into a yes. A removed negation is substantive too.
4. File a second change on a line that already has one waiting. It is refused until the first is decided.
5. Press *Certify transcript* while changes are open. It is refused and names the lines. Accept or reject each, then certify. The transcript locks.
6. Open **R. Lindqvist**. The review window closed three days ago, so new changes are refused.

## Why this fits a litigation-technology full-stack role

A court-reporting product lives or dies on a reliable transcript and a lawyer workflow with no surprises. This demo owns one feature from pixels to queries: a React page and line picker, a Fastify API, and PostgreSQL constraints and a trigger that enforce the rules (reason required for a meaning change, one waiting change per line, no changes after certification) so the record cannot be corrupted by a handler bug. Tests run against the real database.

## Why it is built this way

- The transcript is the record, so a correction never overwrites it. The accepted change is shown struck through beside the original, and the server, not the browser, supplies the original text.
- The rules that must never be broken live in PostgreSQL, not only in the handler: a check constraint for the reason, a partial unique index for one waiting change per line, a trigger that blocks inserts after certification. The API turns each violation into a plain message.
- The typo-or-substantive call is a short readable rule (numbers, negations, how many words move), not a model. A person decides in the end.
- A row lock on the line and a transaction around each filing keep two simultaneous requests from both winning.

## Run it locally

```bash
cd projects/deposition-errata-desk
npm ci
npm test
npm run build && npm start      # http://localhost:8080
```

## Technical details

- TypeScript throughout: a Fastify API and a React front end bundled with esbuild.
- PostgreSQL through PGlite, the real Postgres engine running in process, so the demo needs no database server. State resets on restart; a production version would point the same schema at a hosted Postgres.
- `src/schema.ts` is the schema with its constraints and trigger, `src/store.ts` the transactions, `src/classify.ts` the typo rule.
- Tests (`node --test`) run against the real database: the typo rule, original preserved, reason check, one pending per line, closed window, missing line, certify gate and trigger, and the HTTP routes.
