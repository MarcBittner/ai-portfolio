# Retrieval sign-off desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://retrieval-signoff-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A contact center wants answers retrieved from its SharePoint and Teams content, and its IT and security
teams have to approve the design first. This app runs the four things they ask about.

**Live demo: [retrieval-signoff-desk-demo.tanglement.dev](https://retrieval-signoff-desk-demo.tanglement.dev)**

All content, people and volumes are made up. It runs a local index and calls no AWS service.

## Screens

| Screen | What it does |
|---|---|
| Retrieval API | `POST /v1/retrieve`: hybrid search with citations, filtered by the caller's groups before ranking |
| Cost model | Capacity floor, ingest, change, query and re-embedding cost from rates you enter |
| Re-baseline | Inventoried content against design volumes, with change-control triggers |
| IAM review | First-pass rules over a pasted policy, and a starting least-privilege policy per component |

## API contract

Header `X-Api-Key`. Body: `query`, `caller_id`, and optionally `mode`, `top_k`, `product`, `include_superseded`.
Unknown fields are refused, so a caller cannot name its own groups. Each result carries text, score and a
citation (document, chunk, title, source, URI, character span, last change). `grounded` is false when
nothing the caller may read answers. Errors are `{request_id, api_version, error: {code, message, field}}`
with 400, 401, 404, 422 or 429 (20 requests in 10 seconds).

`contract.handle` serves both the web service and `lambda_handler.py` (API Gateway proxy events).

## Limits

- The demo key is public and there is no sign-in: you pick the caller from a list. A real build takes the
  identity from a verified Entra token and the groups from Microsoft Graph.
- Vectors come from a small local embedding model (`potion-base-8M`), in memory. The design it stands in for
  is Bedrock Knowledge Bases over OpenSearch Serverless with S3 as the landing zone.
- The policy rules find wildcards, inverted grants, open principals and unconditioned role passing. They do
  not replace IAM Access Analyzer or a security review.
- The cost rates are examples, not a price list.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn signoffdesk.api:app --port 8000
```
