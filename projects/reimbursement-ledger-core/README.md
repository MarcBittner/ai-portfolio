# reimbursement-ledger-core

The money core of an employer-funded reimbursement product: an employer deposits funds, members are reimbursed for their own insurance premiums, and every cent that moves is a balanced, append-only ledger transaction. Payments walk a fixed state machine, every write can be retried safely, and the day is reconciled against the bank statement.

**Live:** https://reimbursement-ledger-core-demo.tanglement.ai  (fictional money, in-memory database, no sign-in)

## Try this (about 3 minutes)

1. **Load the sample day.** One 5,000.00 deposit, three reimbursements taken through approve and send, two settled and one returned by the bank. The balances, the reimbursement states and every ledger transaction appear; the trial balance is 0.00.
2. **Retry safely.** Send the same deposit again with the same `Idempotency-Key`: the same answer comes back with `Idempotent-Replay: true` and no second deposit is posted. Same key with a different amount: a 422, because a key belongs to one request.
3. **Walk a payment.** Create a reimbursement, try to settle it before it was sent (409, the allowed states are listed), then press *Take the next allowed step* through approve, send and settle. Each step posts its own balanced transaction.
4. **Break the rules.** Approve 9,000.00 against the remaining funds (402, insufficient funds). *Edit an entry*: the database refuses. *Reverse the deposit*: refused while its funds are held; after cancellations it posts a reversing transaction, and a second reversal is refused.
5. **Reconcile.** Match the ledger's settlements to a bank statement line by line. A clean statement has no breaks. Pick the statement that is 1.00 short, then run it again: the break is on file once.

## Why it is built this way

- **Money is integer cents.** No floats anywhere on the ledger. A transaction whose entries do not sum to zero is rejected before it is written.
- **The ledger only appends.** A database trigger refuses any update or delete of an entry. A correction is a new transaction that reverses the old one; a unique constraint on the reversed transaction means it can be reversed once, even under a race.
- **State and ledger move together.** A payment state changes in the same database transaction as its ledger posting, with a compare-and-set on the old state, so there is no state without its posting. An invariant check counts any that are missing.
- **Retries are safe.** Every money-moving call needs an `Idempotency-Key`. The first answer is stored with a fingerprint of the request; the same key returns it, a different request under the key is refused.
- **Failure paths are part of the model.** A bank return puts the money back in the member's payable and allows a resend or a refund to the employer; a cancelled approval is reversed, not erased.
- **Reconciliation reads the ledger, not the state column.** Expected settlements come from the entries that credited cash; breaks (amount difference, missing, duplicate, unknown line) are stored under a unique key per run.

## Run locally

```bash
cd projects/reimbursement-ledger-core
gradle test bootJar && java -jar build/libs/app.jar   # JDK 21, port 8080
```

## Technical details

- Java 21, Spring Boot 3.3 (web, JDBC), plain `JdbcTemplate`; one static page, no build step. Container: multi-stage (tests run during the image build), non-root, `-Xmx110m`, `GET /health`.
- Schema (`schema.sql`): `account`, `txn`, `entry` (signed `amount_minor`, `CHECK <> 0`), `reimbursement`, `reimbursement_event` (state history with the ledger transaction), `idempotency`, `recon_break`. Debits are positive, credits negative; liabilities show as negative balances.
- Postings: fund (cash against employer funds), approve (employer funds against member payable, needs available funds), send (member payable against in-flight), settle (in-flight against cash), return (in-flight back to member payable), refund (member payable back to employer funds).
- The database is H2 in PostgreSQL mode. The DDL is PostgreSQL-compatible apart from the append-only trigger, which here is a Java trigger and on PostgreSQL would be a plpgsql function. The state is lost on restart.
- The bank, the statement and the employer are simulated: the statement is generated from the ledger plus the chosen fault. There is no card network, no real bank integration and a single currency (USD).
