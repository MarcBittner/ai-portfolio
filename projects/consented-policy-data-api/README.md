# Consented policy data API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://consented-policy-data-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22-339933?logo=nodedotjs&logoColor=white)
![PGlite](https://img.shields.io/badge/PGlite-database-4169E1)

A driver's insurance policy holds more than a lender or a car rental desk needs. Here the
driver consents to named fields, can take the access back, and can see a record of who
read what.

**Live demo: [consented-policy-data-api.demo.tanglement.ai](https://consented-policy-data-api.demo.tanglement.ai)**

All people, companies and policies are invented.

![The auto lender receives three of fourteen fields](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consented-policy-data-api/docs/main.webp)

## Try it

1. Leave the auto lender and Jordan Sample selected and press **Call the API**. The page shows 3 of 14 fields shared.
2. Press **Work out which fields**. A model, or keyword rules, reads the lender's request. The page lists the fields it may ask for and those it refuses. Press **Approve as the driver, then read again** to share the rest.
3. Press **Revoke, then read again**. The page shows 0 of 14 fields.
4. Press **Show the access log**, then **Try to edit it as the API role**. Postgres says permission denied.
5. Press **Edit it as the database owner**. The page reports the chain as broken and names the first broken entry. **Reset the demo** starts over.

## What it does

| Part | What it does |
|---|---|
| Read the policy | Calls the API as a business and shows the shared and withheld fields |
| Ask for more, in plain English | Turns a written request into field names for the driver to approve |
| The driver changes their mind | Revokes the business's consents for that driver |
| Check the record | Shows the latest log rows, checks the hash chain and offers two edit attempts |

The lender, an insurance agency and a car rental desk each have their own list of fields they may hold.

## How the AI is kept honest

- **The database decides which fields a read returns.** A row-level security policy returns a field only if a live consent names it and the business's list allows it. The read query has no permission filter of its own. Limit: this holds for queries run as the role `api_reader`. The database owner sees all 14 fields.
- **The model proposes and code cuts.** The reply is reduced to known field names, then split by the business's list. Proposing shares nothing until a consent is recorded. Limit: a reply saying "do not include date_of_birth" still counts as naming it, and the consent call has no sign-in.
- **A policy read is logged in the same transaction.** If the log row cannot be written, the read fails with it. Limit: the log lives in the same database as the data.
- **The log is a hash chain.** Each row carries a SHA-256 hash that covers the row before it, and the check reports the first row that no longer fits. Limit: removing the newest rows goes unnoticed, and an owner can recompute the whole chain.

![The access log after an edit by the database owner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consented-policy-data-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Node server]
  S -->|read as api_reader| D[(PGlite with row-level security)]
  S --> L[(Hash-chained access log)]
  S -.request text.-> M[Model endpoint, optional]
  M --> C[Known field names, business list] --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run by Node, no web framework |
| Page | One HTML file with an inline script |
| Data | PGlite, an embedded database held in memory |
| AI | A call, when configured, to a `/v1/chat/completions` endpoint |
| Tests | The Node test runner |

## Run it

Tested with Node 22.

```bash
cd projects/consented-policy-data-api
npm ci
npm test
npm start   # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` before `npm start`. The request sends no key and no model name. Without it, keyword rules propose the fields and the page says so.

## Technical details

| File | What it does |
|---|---|
| `src/db.ts` | Tables, the security policy and the sample consent |
| `src/api.ts` | Read, consent, revoke, log, chain check and the two edit attempts |
| `src/scope.ts` | Model call, keyword rules and the cut to the business list |
| `src/server.ts` | HTTP routes |

- **API:** `GET /v1/consumers/:id/policy` takes a bearer key made of `demo_` and the business id. The keys are public placeholders, not secrets.
- **Consent:** a consent lasts 30 days. A request for a field outside the business's list is refused.
- **Privacy:** with a model, at most 600 characters of the request text go to the endpoint. Policy values are not sent.
- **Model failures:** an error, an offline reply, no named field or no answer within 45 seconds by default hands the job to keyword rules.
- **Shared state:** data is in memory and shared by visitors.
- **Not included:** real sign-in for businesses or drivers.
- **Tests:** 9 tests, including one where a consent row names every field and each business still gets only its own list.
