# clinical-order-intake-api

A genetic-testing lab takes orders from clinicians and gets status back from the lab floor. Both sides are messy: people type orders in their own words, lab systems send the same event twice or send step 3 before step 2, and every log line is a place where a patient's name can leak. This demo is the small microservice in the middle: a clear API contract for the clinician-facing screen, patient identity kept out of the order, status events that are safe to receive twice, and a log with nothing identifiable in it.

**Live:** https://clinical-order-intake-api-demo.tanglement.ai (always on; made-up people, no sign-in).

## Try it in three minutes

1. **Place an order.** The box holds a clinician's request in plain words. *Draft the order* pulls out clinician, patient and date of birth with code, and asks a model for the panel and sample type from the same text with names and dates already blanked (the page shows exactly what the model saw). The model's answer is kept only if that panel accepts that sample type; otherwise fixed rules answer and the page says so. *Send to API* returns 201 with a patient token, never the name. *Retry same Idempotency-Key* returns the first order with 200. *Send a bad order* returns 422 with one error per field.
2. **Replay lab events.** Step 3 arrives first and is held; step 1 applies; step 1 again is absorbed as a duplicate; step 2 applies and releases the held 3, so the order jumps two steps; step 4 finishes it.
3. **Prove nothing leaked.** The log shows the same run with the name and birth date replaced, the hash-chained audit trail verifies, and the status topic lists what downstream consumers would receive.

## Why it is built this way

- **The contract is the product.** Validation rules (clinician id shape, date of birth in the past, which sample types each panel accepts) live in one place and come back as field-level errors a front end can show next to the right input.
- **Identity is a separate table.** The order row holds a token; name and date of birth sit in their own table and are never returned by the API.
- **Events arrive at least once.** Dedupe on event id, apply strictly in sequence, hold a gap, refuse a stale step. Retries are safe.
- **A model proposes, code checks.** The model never sees identifiers, and its answer must pass the panel/sample rule.

## Run it

```
docker build -t clinical-order-intake-api .
docker run -p 8080:8080 clinical-order-intake-api
```

Tests: `gradle test` (JDK 21). Without `LLM_GATEWAY_URL` the draft uses fixed rules only.

## Technical details

- Java 21, Spring Boot 3.3 (web, JDBC), H2 in memory, plain SQL schema in `schema.sql` (orders, separate PHI table, event table with unique event id). State resets on restart; one shared session for all visitors.
- `OrderService`: transactional create with `Idempotency-Key` (unique column), event drain loop that applies consecutive sequence numbers. `OrderRequest`: validation. `Phi`: regex masking for dates, SSN, phone, email, MRN and remembered names. `Audit`: SHA-256 chain (16 hex characters shown) and the masked log buffer. `Intake` and `Llm`: draft path through an OpenAI-compatible gateway with a 45 s timeout.
- The status topic and the queue are in-process lists standing in for a managed topic and queue; no cloud service is called. Name masking only knows names it has seen, so it is a demo of the control, not a certified de-identification.
- Container: multi-stage, runs seven tests during build, non-root, `-Xmx150m`, about 125 MB resident, `GET /health`.
