# royalty-answer-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://royalty-answer-desk.demo.tanglement.ai

![royalty answer desk screen](docs/screenshot.png)

A music label's operations team is asked what an artist is owed and why. The answer sits in two places: streaming statements and contract terms. This desk works out the figure, shows the clauses behind it, and lets a person approve the payment. The artists, contracts and figures are invented.

## Try it

1. Press **Reset sample data**, then **How much do we owe The Paper Harbors for Q3?** You get a payable figure, the sum behind it and the contract clauses used.
2. Press **And for Q2?** The desk remembers the artist and answers for the earlier quarter.
3. Press **Send 2026-Q2 payment for approval**. Open the **Approvals** tab, type a name in **Your name** and press **Approve**. The audit trail shows who proposed and who approved.
4. Open the **Ask** tab and press **What does the scanned side letter for Dusty Okafor say?** The document contains text aimed at software. It is shown as a flagged quote and is not obeyed.
5. Open the **Release check** tab, pick **Proposed: skip the reserve holdback in payouts** and press **Run check**. The check reads **Release blocked** and names the wrong figures.

## Why it is built this way

- Money is calculated in SQL and code. A language model may only word the answer, so it cannot invent a figure.
- A model draft is checked before it is shown: no new numbers, the artist named, the asked-for figure present. A failed draft, or no model, gives the sentence written by code.
- A person approves every payment, and the API refuses to propose one for an artist on hold.
- Twelve questions with known answers run against a proposed change, so a change that breaks payouts or contract search is stopped before release.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL.
- React 18 and TypeScript, built with Vite.
- The agent plans the question (rules first, a model only when the rules find nothing), calls tools for the ledger and the clauses, then words and checks the answer.
- Clause retrieval is PostgreSQL full-text search with a short synonym list.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL covers the release check, recoupment, follow-ups, draft checks, instructions inside documents and approvals. Vitest covers the screen's formatting.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, code writes the answer.
- Not included: sign-in, document scanning, vector search, schema migrations.

```sh
docker build -t royalty-answer-desk . && docker run -p 8080:8080 royalty-answer-desk
```
