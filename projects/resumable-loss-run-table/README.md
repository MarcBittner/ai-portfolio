# Five years of claims from four insurers, in one table

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://resumable-loss-run-table.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![DBOS](https://img.shields.io/badge/DBOS-Transact-111111)](https://www.npmjs.com/package/@dbos-inc/dbos-sdk)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
![Claude Opus 5.6](https://img.shields.io/badge/Claude-Opus_5.6-D97757)
![Claude Haiku 5.5](https://img.shields.io/badge/Claude-Haiku_5.5-D97757)

Before a policy renewal, an insurance broker's account manager needs one table of a client's past
claims. Each insurer sends its list (a "loss run") in its own layout. The app builds it,
survives a stop half way, and uses a cheaper AI model only where it has tested well.

**Live demo: [resumable-loss-run-table.demo.tanglement.ai](https://resumable-loss-run-table.demo.tanglement.ai)**

The broker, client, insurers, claims and amounts are made up.

![The finished claims table with the sentence on time and cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resumable-loss-run-table/docs/screenshot.png)

## Try it

1. Press **Build the table**. The 11 pages get a tick one by one.
2. Half way, press **Stop it now**. The worker process is killed. Press **Go on**: a new one carries on.
3. Read the sentence above the table: where it stopped, the time, and the cost against the large model everywhere. Click any figure to see its lines.
4. Open **How it got there** for each step, what the new process was handed, and the check on the new model version.
5. Set the score to 90 and press **Build the table**. Cost falls to under 1 cent, and one 2024 reserve turns red: it is wrong by $2,000.

## What it does

| Part | What it does |
|---|---|
| The table | Claims, paid, still held (reserve) and total, per year and insurer |
| Lines behind a figure | The page, the line, and any older list that was not counted |
| A person's figure | One scan has an unreadable reserve. You type it and press **Use this figure** |
| Score setting | Which model may read which insurer's pages |
| Reset sample data | Clears your run |

## How the AI is kept honest

- **The model only copies, code does the arithmetic.** A reading is refused if a figure is not on the claim's own lines, a claim is missing, or an unreadable figure was filled in. The limit: two figures swapped on one line pass.
- **Each reader is scored per insurer.** On 100 made-up pages the large model gets 97 right, the small one 78 with instructions v1 and 83 with v2.
- **A better total does not ship a worse part.** v2 reads the reserve as paid on Pinwheel pages (0 of 10 right, v1 had 9), so it is stopped for that insurer only. v2 cuts column headings to save tokens and assumes a column order. That flaw was written in on purpose; the misreadings are the model's own.
- **A finished page is not paid for twice.** DBOS saves each page as a step in Postgres. A page being read at the stop is read again, and its cost is counted.

![What happened at each step, and the stopped model version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resumable-loss-run-table/docs/detail.png)

## Who runs it this way

- [DBOS Transact for TypeScript](https://docs.dbos.dev/typescript/tutorials/workflow-tutorial): an interrupted workflow "resumes execution from the last completed step"; steps are "tried at least once but are never re-executed after they complete".
- [DBOS workflow recovery](https://docs.dbos.dev/production/workflow-recovery): "steps may execute more than once", so a page read at the stop is read and counted again.
- [Claude list prices](https://platform.claude.com/docs/en/about-claude/pricing), read 1 January 2027 (the page shows no date).
- [An article on testing AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): keep regression tests, run several trials. Here each page was read once.

## Architecture

```mermaid
flowchart LR
  B[Web page] --> S[Node server]
  S -->|starts and kills| W[Worker: DBOS workflow]
  W --> D[(Postgres)]
  S --> D
  F[Recorded answers] --> W
  W -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript without a framework |
| Server and worker | Node 22, TypeScript |
| Durable steps | DBOS Transact |
| Data | PostgreSQL 15 in the container, through `pg` |
| AI | Recorded Claude answers; optional `LLM_GATEWAY_URL` |
| Tests | Vitest against a real PostgreSQL |

## Run it

Needs Node 22 and an empty PostgreSQL database that you do not care about.

```bash
cd projects/resumable-loss-run-table
export DATABASE_URL=postgresql://user:password@localhost:5432/lossrun
npm ci
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Tests:** the worker is killed during and after each of the 11 pages, and every time the table matches the unbroken run.
- **Data:** `data/make-pages.mjs` writes the right values first, then prints the pages. The mix (35, 35, 10, 20 pages) and codes without a legend were chosen to make the readers differ.
- **Recorded answers:** made with `tools/record.mjs`. Token counts include what the recording tool adds around the prompt. Time is the recorded call time; the screen replays it twice as fast.
- **Gateway:** if set, each page is asked live, twice at most, 20 seconds each. A failed or refused answer gives way to the recorded one, and the step says which.
- **Privacy:** no sign-in, no uploads. A cookie keeps runs apart.
- **Limits:** one worker runs at a time, so a second visitor waits.
- **Assumptions:** policy year is the year of loss.
- **Left out:** PDF and image reading, contact with insurers, advice on cover or price.
- **Main choice:** a worker process that can truly be killed, not a pause flag.
- **At ten times the size:** several workers on a DBOS queue, and pages read side by side.
- **People's data:** none here. Real loss runs can hold names and injuries; legal duties were not researched.
