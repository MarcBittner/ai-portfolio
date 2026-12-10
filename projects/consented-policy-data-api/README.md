# consented-policy-data-api

A driver shares their insurance policy with a business one field at a time. Postgres decides what each business can read, every read is recorded, and the driver can take the access back.

![consented-policy-data-api](docs/screenshot.png)

**Live demo:** https://consented-policy-data-api.demo.tanglement.ai (all people, companies and policies are made up)

## Try it (about 3 minutes)

1. Press **Call the API** as the auto lender. It gets 3 of 14 fields. The query asks for everything; the database returns only what was shared.
2. Press **Work out which fields**. A model reads the lender's plain-English request and names the fields. Date of birth and claims history are refused because a lender does not need them. Press **Approve as the driver** and the next read includes the new fields.
3. Press **Revoke**. The next read returns nothing.
4. Open the access log. Try to edit it as the API role (Postgres refuses), then edit it as the database owner (the check reports which row changed).

## Why it is built this way

- **Permission lives in the database.** A forgotten `WHERE` clause in a new endpoint cannot leak a field, because the rule is a row-level security policy and not application code.
- **Two limits, both required.** A field is readable only if the driver consented to it *and* the business has a reason to hold it.
- **The model proposes, code decides.** Its reply is reduced to known field names and then cut to the business's allow list. Nothing is shared until the driver approves. If the model is unavailable, keyword rules do the same job and the page says so.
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
- One row per policy field, so row-level security works per field. The policy is in `src/db.ts`; the API connects its reads as the unprivileged role `api_reader`.
- `GET /v1/consumers/:id/policy` with `Authorization: Bearer demo_<business-id>`. The keys are demo placeholders, not secrets.
- The access log is a SHA-256 hash chain. It detects an edited or removed middle row. It does not detect removal of the newest rows; a production system would also publish the latest hash somewhere the database owner cannot write.
- Limits of the demo: state is in memory and shared by all visitors, there is no real authentication, and consent is recorded by a button rather than by a signed-in driver.
