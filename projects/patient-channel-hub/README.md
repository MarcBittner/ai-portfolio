# patient-channel-hub

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://patient-channel-hub-demo.tanglement.dev

![one patient timeline built from two health system feeds](docs/screenshot.png)

A patient's visits, lab results, bills and messages often sit in separate health system records. This service takes the feeds from two of them and shows the patient one timeline, without showing anything twice or showing it to the wrong person. When the patient confirms a visit, the answer goes back to the health system, even if that system is down for a while. All people, systems and data are invented.

## Try it

1. Press **Deliver Lakeside feed**, then press it again. The first time the table shows 4 **added** and 1 **stale** (an old version of a visit that arrived late). The second time it shows 4 **duplicate**, and Dana's timeline does not change.
2. Press **Deliver Hillcrest feed**. Two records are **added** and two are **held**, because their patient IDs are not linked to anyone.
3. In section 3, press **Link to Dana** on the `HC-5550` row. It is refused: the name matches but the birth date does not. Press **Link to Dana** on the `HC-9921` row. The chest X-ray report appears on the timeline.
4. Press **Take Hillcrest EMR offline**, then **Confirm visit** on the mammogram. The write-back shows **retrying**. Press **Bring Hillcrest EMR back**: it shows **delivered**, and the EMR received it once.
5. Press **Read another patient's timeline** and **Lakeside writes to Hillcrest's feed**. Both get HTTP 403 and appear in the audit table.

**Reset demo** starts again. Visitors share the demo's data.

## Why it is built this way

- Every record is keyed by source system, resource type, ID and version. Health systems resend and reorder, so applying a feed twice has to be harmless.
- A record with an unknown patient ID is held, not guessed. Linking needs a matching birth date and is written to the audit log, because showing one person another's results is the worst failure here.
- A confirmation is queued first and sent after, under one key per visit. An EMR outage delays it but does not lose it or send it twice.
- Each caller gets a short-lived signed token with only its own scope and patient or source. The server checks the claims, not the page.

## Technical details

- Java 21, Spring Boot 3.3, Spring Security OAuth2 resource server (RS256 JWTs; issuer, audience and expiry checked). Plain JavaScript front end. REST API described in `src/main/resources/static/openapi.yaml`.
- The demo issues its own tokens at `/demo/token/{client}` in place of an OIDC provider. Anyone can ask for one; that endpoint and the `/demo/*` controls exist only for the demo.
- Feeds are FHIR R4 shaped bundles (Patient, Appointment, DiagnosticReport, Invoice, Communication). `Hub.java` holds the rules.
- Tests (JUnit 5, MockMvc): redelivery and late versions, 50 concurrent deliveries of one bundle, held records and refused links, an outage with exactly one delivery, token scopes, and every `/api` route being in the OpenAPI file.
- Not included: a database (state is in memory and resets on restart), full FHIR validation, SMART on FHIR launch, a real EMR connection, or a way to unlink a record.

Run it:

```
docker build -t patient-channel-hub . && docker run --rm -p 8080:8080 patient-channel-hub
```
