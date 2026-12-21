# consent-gated-outreach-platform-lab

A small backend, in TypeScript on Node, for a service that decides who a company may contact and then sends the email or SMS. Three tenants share one control plane. The page lets you break it on purpose (scrambled and dropped sync events, a noisy tenant, a provider outage) and shows what held.

**Live:** https://consent-gated-outreach-platform-lab-demo.tanglement.ai (made-up data, no sign-in, everything in memory).

## Try it in three minutes

1. **Sync.** Press *Revoke email consent for acme-p1 (source)*, then *Deliver scrambled + one duplicate*. The change applies once, the stale and duplicate events are rejected, and no row differs from the source.
2. **Fail closed.** Send email to acme-p1: denied, consent was revoked. Send SMS to acme-p6: denied, because its consent is unknown, not because it is "no". Set the clock to 23:00 and send SMS to acme-p2: quiet hours.
3. **Dropped event.** Revoke consent again, press *Deliver with a dropped event*: the replica now disagrees with the source, and the page lists the row. Press *Reconcile* to repair it.
4. **Rate limit.** *Burst 8 sends as acme, then 1 as globex*: acme gets five 202s then 429s, globex still gets 202.
5. **Outbox.** Take the provider down, run the worker three times: the message retries, then lands dead. Bring it back: dead items are not resent.
6. **Review.** *Generate review* lists findings from the audit log with the timeline, and two invariants: duplicate deliveries and leftover drift. Both should be 0.

## Why it is built this way

- **Idempotent apply.** Change events carry a sequence number and the row version. A repeated event or an older version is rejected, so replay order does not matter.
- **Reconcile as a backstop.** A stream can lose events; a periodic comparison against the source repairs drift and logs every repair.
- **Fail closed.** Unknown person, unknown consent and unknown tenant are denials. Another tenant's person answers like an unknown id.
- **Per-tenant token bucket** with an injectable clock, so tests do not sleep.
- **Outbox with an idempotency key.** The same key queues once; three failed attempts dead-letter; recovery does not resend.
- **Everything is audited**, and the review is built only from the audit log.

## Run it

```bash
npm install
npm start        # http://127.0.0.1:8080
npm test
```

## Technical details

Node 22 with native type stripping, no runtime dependencies, `node --test`. The queue, replica and outbox are in-memory stand-ins for the usual choices (a change-data-capture stream, a managed database, a message queue); the gates and invariants are the part that carries over. Not modelled: a real broker, search indexing, a workflow engine.
