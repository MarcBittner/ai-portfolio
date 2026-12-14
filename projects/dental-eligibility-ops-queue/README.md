# Dental eligibility ops queue

Every upcoming dental appointment needs an insurance eligibility check. Payer systems time out, rate-limit and go down,
and the answer often hides a condition in a free-text note: a referral first, prior authorization for crowns, a
visit limit per year. This app runs the checks as a work queue, retries what can be retried, and hands a person only
what needs a person, so the billing team stops re-checking by hand.

**Live:** https://dental-eligibility-ops-queue.demo.tanglement.ai

## Try it (about two minutes)

1. Press **Load tomorrow's appointments**. Ten checks run. Watch the retries.
2. Press **Send the same file again**. Nothing is queued twice.
3. Open **C. Haddad**. The payer note requires a referral for periodontal scaling. Ask the model to read the note, then approve with a reason.
4. Open **D. Lindqvist**. The payer was down for all four tries. Press **Retry check**.
5. Open **J. Osei**. Crowns need prior authorization after the third visit: the check flags it before the appointment.

All patients and payers are invented.

## Why it is built this way

- **Code decides who is cleared.** The model only reads the payer note, and each claim it makes must quote the note
  word for word or code throws it away. Only a person can clear a flagged visit.
- **Failures are expected.** Temporary errors back off and retry. A rejected member ID goes straight to a person,
  because retrying cannot fix it.
- **Nothing is lost or done twice.** A worker that dies mid-check loses its lease and another picks the job up.

## Run it

```bash
docker build -t eligibility-queue . && docker run -p 8080:8080 eligibility-queue
```

## Technical details

TypeScript, Node.js, Prisma and PostgreSQL in one container.

| Concern | How |
|---|---|
| Queue | A Postgres table; workers claim with `FOR UPDATE SKIP LOCKED`, soonest visit first |
| Idempotency | Unique `(batch, visitRef)` key with `skipDuplicates` |
| Retries | Exponential backoff with jitter, `Retry-After` honoured, four attempts, then review |
| Crash recovery | Time-limited lease; an expired `RUNNING` job can be claimed again |
| Stale writes | Results are written only if the attempt number still matches (fencing) |
| Review | Guarded state transition, so a double click decides once; approving needs a note |
| Audit | Every attempt and decision is an event row |
| Model | Shared gateway, quote-checked output, labelled fallback to a rules reader |

The payer clearinghouse is simulated (`src/payer.ts`) so each failure happens on demand.

```bash
npm ci
npm run typecheck
npm test        # queue tests run when DATABASE_URL points at a Postgres with the migration applied
npm run eval    # note reader regression set; fails if a requirement is missed
```

The regression set has twelve short notes written alongside the rules reader. It guards against regressions and is
not a measure of accuracy on real payer text.
