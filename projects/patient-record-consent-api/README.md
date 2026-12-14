# patient-record-consent-api

A patient shares parts of their health record with an app one field at a time, like a scoped sign-in grant. Postgres decides what each app can read, every read is recorded, and the patient can take the access back.

**Live demo:** https://patient-record-consent-api.demo.tanglement.ai (all people, apps and records are made up)

## Try it (about 3 minutes)

1. Press **Call the API** as the pharmacy app. It gets 3 of 14 fields (allergies, medications, date of birth). The query asks for everything; the database returns only what the patient shared.
2. Press **Work out which fields**. A model reads the app's plain-English request and names the fields. Mental health notes and home address are refused because filling a prescription does not need them. Press **Approve as the patient** and the next read includes the new fields.
3. Press **Revoke**. The next read returns nothing.
4. Open the access log. Try to edit it as the API role (Postgres refuses), then edit it as the database owner (the check reports which row changed).

## Why it fits patient identity and access work

Patient-facing identity software has to answer "who may see which part of this person's record, and can we prove it". This demo is that question in TypeScript on Node: per-app, per-patient scopes, a database-enforced limit that a new endpoint cannot bypass, a patient-controlled revoke, and a tamper-evident audit trail.

## Why it is built this way

- **Permission lives in the database.** A forgotten `WHERE` clause in a new endpoint cannot leak a field, because the rule is a row-level security policy and not application code.
- **Two limits, both required.** A field is readable only if the patient consented to it *and* the app has a reason to hold it.
- **The model proposes, code decides.** Its reply is reduced to known field names and then cut to the app's allow list. Nothing is shared until the patient approves. If the model is unavailable, keyword rules do the same job and the page says so.
- **No unrecorded reads.** The log row is written in the same transaction as the read.

## Run it

Needs Node 22.18 or later.

```
npm install
npm test
npm start          # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to use a model.

## Technical details

- TypeScript run directly by Node; the only runtime dependency is PGlite (Postgres compiled to WebAssembly, in process).
- One row per record field, so row-level security works per field. The row-level security policy is in `src/db.ts`; the API connects its reads as the unprivileged role `api_reader`.
- `GET /v1/consumers/:id/record` with `Authorization: Bearer demo_<app-id>`. The keys are demo placeholders, not secrets.
- The access log is a SHA-256 hash chain. It detects an edited or removed middle row. It does not detect removal of the newest rows; a production system would also publish the latest hash somewhere the database owner cannot write.
- Limits of the demo: state is in memory and shared by all visitors, there is no real authentication, and consent is recorded by a button rather than by a signed-in patient.
- Not in this demo: OpenID Connect, OAuth 2.0 or SAML sign-in, React, Kubernetes. Consent here is the authorization layer that sits behind such a sign-in.
