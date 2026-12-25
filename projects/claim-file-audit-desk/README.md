# Claim File Audit Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-file-audit-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Postgres](https://img.shields.io/badge/Postgres-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
![Claude](https://img.shields.io/badge/Claude-D97757)

Someone who runs claims at a public adjusting firm needs to know where every property claim
stands without asking each adjuster. This app moves each file through seven stages with a time
limit, audits the files, scores the adjusters, and answers questions from the written standards.

**Live demo: [claim-file-audit-desk-demo.tanglement.dev](https://claim-file-audit-desk-demo.tanglement.dev)**

The firm, people, claims and figures are invented.

![The list of claim files, with late files and failed checks marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-file-audit-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, open **Harbor Lane Bakery** and press **Hand off to next stage**. It is refused, because the estimate is not on file.
2. Press "Add Estimate" and hand off again, then "Add Proof of loss" and hand off once more. The file is now with the carrier. **Submitted within 30 days** goes from 63% to 67%, and one fewer file is past its timer.
3. Open **Juniper Court HOA**, type a few words in **What was said** and press **Log contact**. The failed contact check passes and the **45-day audit score** goes from 82% to 84%.
4. Open **Orchard Packing Co** and press **Send to backlog** under a failed check. It shows up in the findings table. **Write weekly pre-read** prints notes for the review meeting.
5. Under **Claims AI**, press **Ask**. The answer names the standard it came from, and the line below says whether a model wrote it.

## What it does

| Part | What it does |
|---|---|
| Claim files | Lists each file with its stage, timer and checks passed, filtered by late or failing |
| File audit | Runs up to six checks on the open file and shows the evidence for each |
| Calls and emails | Logs contact with the client or the carrier |
| Claims AI | Answers a question from the seven written standards |
| Scorecards by pod and adjuster | Compares teams and people, with a CSV download |
| Findings: system fixes and coaching | Collects failed checks a person has raised, and writes the weekly notes |

## How the AI is kept honest

- **An answer must cite a standard it was given.** Code reads the citations in the model's text. If there are none, or one it was not given, the app quotes the best matching standard instead. It checks the citation, not the wording: a wrong number next to a real citation would pass.
- **An off-topic question stops before the model.** The app first searches the standards for shared words. With no match it says that no written standard covers the question. An unrelated question that shares a word still goes through.
- **The model has no part in the scores.** One database view decides each pass and fail, and the cards, scorecards, CSV and weekly notes read it. The scores are only as good as what people log.
- **A stage closes only when its document is ticked as on file.** The server refuses the hand-off, even if someone calls it directly. The tick is a person's word: the app takes no uploads and does not read documents.

![A hand-off refused because the estimate is missing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-file-audit-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> D[(Postgres: claims, checks view, scorecards)]
  A --> S[Word search over the standards]
  S -->|up to three standards| M[Claude or model gateway]
  M --> C[Citation check]
  C -->|passes| B
  C -->|fails: quote the standard| B
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Server | Python 3.11, FastAPI |
| Data | Postgres through psycopg, with the checks and scorecards as SQL views |
| AI | Claude through the Messages API, or a gateway at `LLM_GATEWAY_URL` |
| Tests | pytest against a real Postgres, and Vitest for the page logic |

## Run it

Needs Python 3.11, Node 22 and an empty Postgres database. The app drops and rebuilds its own `desk` schema at each start.

```bash
cd projects/claim-file-audit-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm run build && cd ..
export DATABASE_URL=postgresql://user:password@localhost:5432/claims
export ANTHROPIC_API_KEY=...   # optional
pytest
python -m claimdesk            # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in and visitors share one set of data. A question goes to the model with the open file's reference, type of loss, stage, age and failed checks, but not the client's name.
- **Model:** `CLAUDE_MODEL` picks the Claude model. If the model fails or no model is set, the app quotes the standard and says so.
- **Search:** standards are found by word overlap. That suits a handful of documents, not a large library.
- **Data:** twelve sample files, dated from the day the app starts. A restart or a reset brings them back.
- **Tests:** they cover the stage gate, the score changes, the citation check and the shape of the Claude request. They do not call a real model.
- **Limits:** a finding stays on the list after its check later passes.
- **Not included:** sign-in, file uploads and schema migrations.
