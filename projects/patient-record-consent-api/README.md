# Sharing a health record one field at a time

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patient-record-consent-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1?logo=postgresql&logoColor=white)](https://pglite.dev/)

A patient wants an app, such as a pharmacy's, to see what it needs from their health record
and no more. Here the patient shares single fields, the database holds back the rest, each
read is written down, and the patient can take the access back.

**Live demo: [patient-record-consent-api.demo.tanglement.ai](https://patient-record-consent-api.demo.tanglement.ai)**

The patients, apps and records are invented.

![A read of the record showing shared and withheld fields](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-record-consent-api/docs/main.webp)

## Try it

1. With patient Jordan Sample selected, press **Reset the demo**, then **Call the API**. The pharmacy app gets 3 of 14 fields.
2. Press **Work out which fields**. The app's written request becomes a list of fields. Fields it has no reason to hold are listed as refused.
3. Press **Approve as the patient, then read again**. The read now includes what was approved.
4. Press **Revoke, then read again**. The app now gets nothing.
5. Press **Show the access log**, then **Try to edit it as the API role**, which the database refuses. Press **Edit it as the database owner** and the check names the first broken row.

## What it does

| Part | What it does |
|---|---|
| Read the record | Calls the API as an app and shows shared and withheld fields |
| Ask for more, in plain English | Turns a written request into field names for the patient to approve |
| The patient changes their mind | Revokes the app's access to that patient |
| Check the record | Shows the access log and tests whether edits to it are refused or noticed |

## How the AI is kept honest

- **The model only proposes field names.** Its reply is reduced to known field names, then split by the app's allow list. Sharing takes a separate consent call. The reply is searched for the exact field ids, so an id it names in order to exclude it is still picked up.
- **The database decides what a read returns.** A row-level security policy requires both the patient's consent and the app's allow list. It applies when the query runs as the reader role; code that skipped that switch would see the whole table.
- **A read is logged as it happens.** The log row is written in the same transaction as the read.
- **Each log row is chained to the one before.** A row edited without new hashes is reported. An owner who cuts off the newest rows is not caught.

![The access log after an edit by the database owner was noticed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-record-consent-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page or API client] --> S[Node server]
  S -.optional.-> M[Model endpoint]
  S -->|reader role| P[(PGlite with row-level security)]
  S --> L[(Hash chained access log)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node |
| Data | PGlite, run inside the server process |
| Model | Off unless `LLM_GATEWAY_URL` is set; keyword rules answer otherwise |
| Tests | Node's built-in test runner |

## Run it

The package asks for Node 22.18 or later.

```bash
cd projects/patient-record-consent-api
npm ci
npm test
npm start          # http://localhost:8080
```

## Technical details

- **API:** `GET /v1/consumers/:id/record` with a bearer token made of `demo_` and the app's id. These keys are public placeholders, not secrets.
- **Consent:** one row per approval, ending after 30 days. Revoke ends that app's approvals for that patient.
- **Fallback:** keyword rules are used when no model is set, or it fails, times out or names no field. The page says which was used.
- **Privacy:** no more than the first 600 characters of the request go to the model; record values are not part of that prompt.
- **State:** in memory and shared by visitors. A restart, **Reset the demo** or a log over 500 rows seeds it again, including the pharmacy's starting consent.
- **No real sign-in:** anyone who can reach the server can record consent, revoke it or read the log.
- **Tests:** allow lists, consent per app and patient, revoke and expiry, the log, model reply parsing and error answers.
- **Not included:** OpenID Connect, OAuth or SAML sign-in, and a hash published outside the database.
