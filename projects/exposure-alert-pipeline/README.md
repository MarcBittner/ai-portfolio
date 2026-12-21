# Exposure alert pipeline

When an executive's personal data turns up somewhere it should not be (a data-broker listing, a breached password, a home address, malware on a device), someone has to find out fast and the right person has to act. This demo is the service in the middle: it takes those signals in over a REST API, scores them, opens one case per real problem, and tells the right queue, without ever storing the raw personal data.

Open the page and press **Run guided scenario**. It sends a critical malware alert, repeats it with the same Idempotency-Key (no duplicate), reuses the key with different data (refused), reports a breached credential and then sees it again under a new key (one case, two sightings), and finally makes the notification service fail so you can watch the retries and the dead-letter queue. Switch the user to a member to see that they only get their own cases, and are refused the event queue.

## What it shows

- **Cloud-native service, event-driven:** an ingest API accepts work (202), a worker processes it asynchronously with retries and a dead-letter queue.
- **Reliability:** idempotency keys, exponential backoff (1 s, 2 s, 4 s), transactional case writes so a failed notify leaves nothing half-written, replay from the dead-letter queue.
- **Security and privacy:** bearer-token roles, members confined to their own account, emails, phones and addresses masked before storage, a hash fingerprint used for de-duplication, an audit trail of operator actions.
- **Data:** a relational schema with versioned migrations and indexes.
- **Tests:** unit tests for scoring and masking, pipeline tests with an injected clock (no sleeping), and API tests over real HTTP.

## Run it

```
npm install
npm test
npm start        # http://localhost:8080
```

Demo tokens: `demo-analyst`, `demo-alice`, `demo-bob` (sent as `Authorization: Bearer <token>`).

## Technical details

TypeScript on Node 22 (type stripping, no build step), `node:sqlite` for storage, no runtime dependencies. `src/pipeline.ts` holds ingest, the worker tick and the dead-letter replay; `src/classify.ts` the scoring rules; `src/redact.ts` masking and fingerprints; `src/db.ts` migrations; `src/app.ts` the HTTP routes. The clock is injected, so retry timing is tested without waiting. Storage is in memory by default (`DB_PATH` for a file), so a restart clears the demo data.
