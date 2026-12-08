# provider-event-orchestrator

A people-and-payments platform that relies on outside providers (payroll, benefits, bank payouts) has to turn their messy event streams into one trustworthy ledger. This demo is that layer. It plans a hire across the providers, absorbs a scripted day of provider traffic, finds the mismatches against the company's own ledger, and lets a model propose fixes that code checks before a person approves them.

**Live:** https://provider-event-orchestrator.demo.tanglement.ai (always on; made-up providers, amounts and people, no sign-in).

## Try it in three minutes

1. **Plan a hire.** The box is pre-filled: *a full-time engineer in Germany, starting 2027-02-01, 6,500 EUR a month*. Press *Plan it*. The model reads the sentence into country, worker type, date and amount. Code compares each of those against the text and keeps the model's answer only if they agree. Then code, not the model, builds the steps: payroll provider, benefits provider, bank payout, with human gates where a rule says so. *Contractor in Germany* shows the classification review gate. *City we do not cover* is declined with a reason and no steps.
2. **Replay a day of provider traffic.** Press *Replay and reconcile*. Seventeen webhook events and four outbound calls are processed. One event is delivered twice (absorbed), one arrives before the one it depends on (held, then released in order), a bank outage burns three retries, trips a circuit breaker and dead-letters the call, and one event carries a memo that tries to give the system orders (kept as text, ignored as a command).
3. **Fix the mismatches.** Six lines do not match the ledger: two amount differences (one small, one large), a duplicate charge, a missing payout, a wrong currency and a settlement with no ledger line. For each, *Ask the model* returns one action from a closed list. *Wrong draft* feeds the checker a bad answer on purpose: the checks reject it with the reason and a replacement from fixed rules takes its place. Approve or decline; each decision is a hash-chained audit entry.
4. **Eval table.** Five suites run with no model: discrepancy classes, ingest behaviour, a proposal validator (7 accept, 8 reject cases), offline drafts, and hire-request parsing.

Every model answer is labelled with the tier that produced it. The shared gateway tries free hosted models first and falls back to a small CPU model; when that happens the page says so. If the model's answer is not JSON, or fails a check, the page shows what failed and uses the fixed-rules answer, labelled as such.

## Why it is built this way

- **The model reads and proposes; code decides.** Amounts, countries, gates and verdicts come from tested code. A model proposal is only a candidate.
- **Provider events are untrusted.** Idempotency by event id, per-entity ordering, bounded retries with backoff, and a circuit breaker per provider are the boring parts that keep a platform that composes third parties from corrupting its own books.
- **No automatic money moves.** A ledger edit is allowed only within 1% of the expected amount; a refund must equal the overcharge exactly; a currency mismatch can only be escalated.
- **Free text from a provider never becomes an instruction.** Memo fields are matched against instruction patterns, quarantined and never put into the model's prompt.

## Run it

```
docker build -t provider-event-orchestrator .
docker run -p 8080:8080 -e LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai provider-event-orchestrator
```

Without `LLM_GATEWAY_URL` everything works on the fixed-rules path. Tests: `gradle test` (JDK 21).

## Technical details

- Kotlin 1.9, Spring Boot 3.3 (web only), JDK 21, Gradle. State is in memory and rebuilt on start; one global session, so concurrent visitors share the replay and the audit trail.
- `Ingest.kt`: dedupe on event id, per-entity sequence with a hold buffer, retries 1s/2s/4s on a logical clock (no sleeping), breaker opens after 3 consecutive failures for 30 s and short-circuits later calls.
- `Reconcile.kt`: ledger vs settled events, five discrepancy kinds. `Proposals.kt`: per-kind allowed actions and amount rules, offline proposer, scripted wrong drafts, model path via `Llm.kt` (OpenAI-compatible gateway, 45 s read timeout, up to 3 tries when the gateway answers busy (429), visitor id forwarded).
- `Planner.kt`: rule extraction as ground truth, model extraction accepted only on exact agreement, step builder with gates (classification review, local entity, 14-day provider lead time, finance approval over 20,000 a month).
- `Audit.kt`: SHA-256 chain, truncated to 16 hex characters for display. `Eval.kt`: the five suites; `OrchTest` runs them and the unit cases.
- Container: multi-stage, runs the tests during build, non-root, `-Xmx256m`, about 115 MB resident at idle, `GET /health`.
- Known limits: providers are scripted, not live APIs; the eval cases are labelled by hand from the same scripted day and guard regressions rather than measure the model; the ledger-edit threshold is a policy chosen for the demo.
