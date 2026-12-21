# Test results status service

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A genetic-testing lab has to tell three audiences where a test stands: the patient waiting for an answer, the clinic that ordered it, and billing. Each needs a different view of the same case, and the lab systems feeding it send events that arrive twice, late or all at once. This demo is the small Java microservice in the middle: a versioned REST API, one relational record per case, and a view per audience that never shows more than that audience should see.

**Live:** https://test-results-status-service-demo.tanglement.ai (always on; made-up people, no sign-in).

## Try it in three minutes

1. **One case, three screens.** Pick a case. The patient sees a sentence in plain words and a step count. The clinic sees the panel, the technical stage and a patient token. Billing sees only the panel and whether the case is billable. No screen carries the full name.
2. **Lab events, twice and out of order.** *Send next stage* moves the case forward and the patient sentence changes. *Send the same event again* is absorbed (200, nothing changes). *Send an older stage* is refused as stale and the case stays where it was. *Send a malformed event* returns 422.
3. **Requirements, checked live.** Five stakeholder needs are listed with the route that serves each. *Run acceptance checks* tests every one against the running service. *Burst* fires 2,000 events from 8 workers at one case and shows that the final state is still consistent.

## Why it is built this way

- **Requirements become routes.** Each stakeholder need maps to one endpoint under `/api/v1` and one check that fails if the need is no longer met.
- **Views are shaped by role on the server.** The patient view has no token or panel code, the clinic view has no name, billing has neither. The name lives in its own table and is read only for the patient's first name.
- **Events are safe to retry.** The event id is a primary key, and a case only moves to a higher stage in a single conditional update, so concurrent workers cannot move it back.
- **Plain answers for plain mistakes.** 202 applied, 200 duplicate or stale, 404 unknown case, 422 malformed.

## Run it

```
docker build -t test-results-status-service .
docker run -p 8080:8080 test-results-status-service
```

Tests: `gradle test` (JDK 21).

## Technical details

- Java 21, Spring Boot 3.3 (web, JDBC), H2 in memory, plain SQL in `schema.sql` (cases, patients, events with unique event id, reads). State resets on restart and is shared by all visitors.
- `StatusService`: transactional `apply` (insert event, then `UPDATE ... WHERE stage < ?`), role views, access counts per role. `Requirements`: the stakeholder list, the live checks and the concurrent burst. `Api`: routes, `GET /health`.
- No cloud service is called. The queue the lab would publish to is stood in for by the POST route.
- Container: multi-stage, runs the tests during build, non-root, `-Xmx150m`.
