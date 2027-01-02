# What did this client really promise?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://what-did-the-client-promise-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A coach has twenty minutes before a call with a real estate agent. What did the agent promise last
time, and was it done? This page reads two calls and lists only what the client really committed to,
each with their own words and where it stands today.

**Live demo: [what-did-the-client-promise-demo.tanglement.dev](https://what-did-the-client-promise-demo.tanglement.dev)**

The clients, the coach, the calls, the client database (CRM) rows and all figures are made up. No CRM is connected.

![The sentence to begin with, and each promise with the words it rests on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/what-did-the-client-promise/docs/screenshot.png)

## Try it

1. Press **Prepare my next call**. On top is the sentence to begin with: the twelve calls moved to January 8.
2. Press **1 left out: nobody promised it**. The coach suggested an assistant. Dana only said "I hear you."
3. Under **What did Dana answer about the assistant?** choose **Yes. I'll place the ad by January fifteenth.** A fifth line appears: the ad, not the hiring.
4. On the open house line press **Why not missing?**, then **Load the next batch**. "Still syncing" becomes "Kept".

**Show me in 4 steps** walks this path. **Reset sample data** goes back.

## What it does

| Part | What it does |
|---|---|
| Sentence on top | Built by code from the list, moved promises first |
| Promise lines | Up to five, each with its state, sentence, call and minute |
| No record of it | Past due, no row, and the copy covers that whole day |
| Still syncing | The copy ends before the day does |
| Left out | Each refused sentence and why |

## How the AI is kept honest

A Claude model reads the calls, then judges each claim without seeing why it was proposed. Its answers were
recorded once while building. Checks, SQL and dates run at every press.

- **A quote must be in the call.** Code looks for the exact words in that turn, call and client.
- **A real quote is not yet a promise.** A coach's idea counts only when the client's next turn takes it on. Wishes, conditions, other people's promises, finished things, questions and refusals are left out.
- **Both must say yes.** Code and the second reading. If the second reading cannot tell, the line goes under **Ask her**.
- **Dates come from the day of the call.** No date said means no date.
- **Absence needs cover.** Each batch says up to which time it is complete. A partial batch does not move that point.

![A sentence that stands in the call, left out, with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/what-did-the-client-promise/docs/detail.png)

## The count

Twelve pairs of made-up calls were used for building and 12 were kept aside and run once. On the 12 kept
aside (139 things that sound like promises, 73 of them not):

- **1 thing shown that nobody promised:** a remark about plans for the week.
- **22 of 66 real promises missed.** The rules are strict about the wording.
- **2 moved promises** stood as new ones.
- **58 left out, all with a sentence that really is in the call.**

The limit: we wrote the calls and answers ourselves, so this says nothing about real calls.
`python -m callprep.evalrun --check` fails if a change lets one more unsupported promise through or loses one.

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A -->|one client per transaction| D[(PostgreSQL, forced row security)]
  V[WebVTT transcripts and CRM batches] --> D
  A --> P[pipeline.py and checks.py]
  R[recorded.jsonl: two readings] --> P
  P --> S[status.py: where it stands]
```

## Stack

| Layer | Choice |
|---|---|
| API and pipeline | Python 3.11, FastAPI, Uvicorn, Pydantic, psycopg, plain SQL files |
| Data | PostgreSQL 15 in the container |
| Page | TypeScript, React 18, built by Vite, built files committed |
| Model | Recorded answers of a Claude model |
| Tests | pytest against a real PostgreSQL, Vitest, ruff, tsc |

## Run it

Needs Python 3.11, Node 22 and an empty PostgreSQL database whose user may create roles. The app drops and
rebuilds the schema `callprep` there.

```bash
cd projects/what-did-the-client-promise
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user:password@localhost:5432/callprep
pytest -q
cd web && npm ci && npm run typecheck && npm run build && npm test && cd ..
python -m callprep
```

Then open http://localhost:8080.

## Who runs it this way

Each page was opened while building:

- [Claude citations](https://platform.claude.com/docs/en/build-with-claude/citations): "citations are guaranteed to contain valid pointers to the provided documents." That is where, not whether it supports the claim.
- [Claude structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs): "The API returns a 400 error if you enable citations with `output_config.format`." So a typed record needs its own check.
- [Evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): "Test both the cases where a behavior should occur and where it shouldn't."

## Technical details

- **Privacy:** no sign-in, nothing typed, nothing stored. A visitor's change is rolled back after the answer.
- **Apart:** forced row level security, an app role that owns no table, and proof keys over client, call and turn.
- **Assumption:** two calls are found by client and date, so no vector search. pgvector pays once many months are searched by meaning.
- **Left out:** phone app, chat, speech to text, scores, writing to the CRM, sign-in, agent frameworks, a live model.
- **Main choice:** rules plus a second reading, not one prompt, which could not be checked.
- **Ten times the size:** queue the readings, version the records, keep a covered-until point per source.
- **Real data:** in the firm's database, with consent to record, access control, retention and deletion.
