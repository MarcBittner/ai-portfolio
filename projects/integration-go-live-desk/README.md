# integration-go-live-desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An enterprise integration goes live when the orders in the storefront, the OMS, the ERP and the carrier system agree, when identity works for both staff and partners, and when someone can say why it is safe to cut over. This desk walks that path for three fictional customers: it reads the technical handoff (systems, owners, risks, phases with exit criteria), pushes ten orders from a signed OMS webhook stream through middleware into ERP and TMS REST APIs, checks Okta SAML and Entra ID OAuth claims, and ends in a go or no-go with a named owner for every blocker.

The middleware runs in two modes side by side. Naive takes events as they arrive. Hardened verifies the HMAC signature, dedupes by event id, holds a shipment until its order exists, retries 503 and 429 with backoff that honours Retry-After, and dead-letters what cannot be fixed. Six scenarios break each: clean, replayed webhooks, shipments before orders, a tampered signature, a dropped field and an ERP outage.

Synthetic data: fictional customers and systems; no real tenants, tokens or people.

## Try this (about 3 minutes)

1. Handoff: choose "Industrial distributor", read the risks (two identity providers, CRM with no owner).
2. Run: scenario `duplicates`, middleware `naive`: duplicate sales orders appear in the ERP. Switch to `hardened`: the replays are skipped and the run balances.
3. Run `tampered` and `schema-drift` hardened: the bad events land in the dead-letter queue with a reason. Run `erp-outage`: orders still arrive after 503s and a 429.
4. Identity: check `saml-cert-expired` and `oauth-missing-scope`. Send a signed and a tampered webhook to the live receiver, and run a GraphQL query against the storefront connector.
5. Gate: decide with the choices above. A blocked gate lists each blocker and who owns the next action.

## Technical details

- Python 3.11, FastAPI, pydantic, one static page, no database, no model call. Container: non-root, serves on `$PORT`, `GET /health`, 128 MB.
- `sim.py`: customers, systems (REST, GraphQL, webhook), deterministic event streams per scenario, HMAC-SHA256 signing over `id|order|seq|type`.
- `pipeline.py`: the two policies, an ERP stub with 503/429 plus Retry-After, a 4-attempt retry budget with a virtual clock (no sleeping), 422 not retried, held events released when their order is created, reconciliation counts.
- `graphql.py`: a small GraphQL subset (`{ orders(first: N) { fields } }`) with field validation errors. `gate.py`: handoff plan, SAML assertion and OAuth token claim checks, go/no-go with owners.
- API: `GET /health`, `GET /api/catalog`, `GET /api/handoff/{customer}`, `POST /api/run`, `POST /api/gate`, `POST /api/graphql`, `GET /api/webhook/sample`, `POST /api/webhook` (401 on a bad signature).
- Tests: `tests/` (duplicates, ordering, tamper, drift, outage wait, identity cases, gate, GraphQL, webhook receiver). CI: `projects-ci`.
