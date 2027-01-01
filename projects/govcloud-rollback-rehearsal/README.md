# GovCloud rollback rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://govcloud-rollback-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1?logo=postgresql&logoColor=white)](https://pglite.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A release that runs well in the commercial cloud can get stuck half-way into GovCloud. By then the database has changed,
and the old release may no longer work on it. For the engineer who promotes it, this page rehearses the promotion first. It shows where it would stop,
and how to make sure the old release can come back.

**Live demo: [govcloud-rollback-rehearsal-demo.tanglement.dev](https://govcloud-rollback-rehearsal-demo.tanglement.dev)**

The product, releases, accounts, models and data are invented.

![The sync stopped at wave 2, with the old release unable to come back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/govcloud-rollback-rehearsal/docs/screenshot.png)

## Try it

1. Open the page. It says **HOLD**: 4.8.0 stops at **Wave 2**, and 4.7.2 cannot come back. Below the table are the statements that PostgreSQL refused.
2. Press the button "Correct 4 wrong values". Nothing stops the sync now, yet the answer is still **HOLD**: the migration cut off 4.7.2.
3. Press **Write a migration with a way back**. You see the new SQL, a clean-up for later, and eight checks it passed.
4. Press **Use it and rehearse again**. The answer turns to **GO**. **Left for later** says which workload must move before the clean-up.
5. Press **Download change record**, or choose the release **4.7.3, a one-line patch**, which is held for a different reason.

## What it does

| Part | What it does |
|---|---|
| The sync, step by step | Lists the Argo CD hooks and waves, which release runs in each, and whether you can go back from there |
| What is wrong for GovCloud production | Compares images, signatures, Secrets, ConfigMaps, ARNs, regions, models and outbound hosts with a list of what the destination holds |
| A migration with a way back | Splits a migration into a part that ships now and a clean-up for later |
| Use your own release | Takes your rendered manifests, migrations, tables and SQL |
| Download change record | Writes the result, open findings, changes and file fingerprints as Markdown |

## How the AI is kept honest

- **PostgreSQL judges the SQL, not the model.** The migration and the SQL of both releases run in a real PostgreSQL inside your browser. The limit: it knows only the statements and sample rows you give it. Without SQL of the old release, or without the image list of the destination, the answer stays HOLD.
- **A model draft passes the same eight checks as the rules' version.** One lets both releases write, then compares the old and the new column row by row. Another compares the final tables with those of the original migration. A failed draft is dropped, and the page names the check. The limit: speed and locks on large tables are not tested.
- **The screen says who wrote the SQL.** Fixed rules write the first version. A model is asked only when you press **Ask a model for its version**. The limit: if no model answers, you keep the version of the rules.
- **The rules say no when they have to guess.** A changed column type, or a required column whose rows hold several values, is left to a person with the reason. The limit: constraints on a renamed column are refused too.

![The rewritten migration with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/govcloud-rollback-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Manifests, migrations, SQL, destination file] --> P[React page]
  P --> W[Web worker]
  W --> R[rehearse.ts: waves, boundary, way back]
  W --> X[rewrite.ts: rules and checks]
  R --> D[(PostgreSQL in the browser)]
  X --> D
  P -. only on request .-> A[FastAPI]
  A -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Database | PostgreSQL in the browser, through PGlite |
| Server | Python 3.11, FastAPI, Uvicorn, httpx |
| Sample release | A Helm chart in `chart/`, rendered by `scripts/render.sh` |
| Tests | Vitest against the same PostgreSQL, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.18 or newer.

```bash
cd projects/govcloud-rollback-rehearsal
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
python -m uvicorn rehearsal_host.main:app --port 8080
```

Then open http://localhost:8080. In a pipeline, run `node src/cli.ts` in `web` with a folder that holds the seven files. It exits with 0 for go, 1 for hold and 2 for input it cannot read.

## Technical details

- **Privacy:** your files are read in the browser. Asking a model sends table definitions, migrations and both SQL lists to the server, which does not store them.
- **Configuration:** set `LLM_GATEWAY_URL` for a model, with `LLM_MODEL` and `LLM_API_KEY` if it needs them.
- **Limits:** a rehearsal that takes longer than 30 seconds is stopped. Reloading the page starts over.
- **Assumptions:** the destination file is true, and Argo CD waits for each wave.
- **Left out:** FIPS endpoints, custom resource definitions, IAM permissions and cluster capacity.
- **Main choice:** the database runs in the page, so files from inside a boundary need not leave it. A PostgreSQL on the server would run visitors' SQL there.
- **At ten times the size:** run the command in the pipeline and fill the destination file by a nightly job.
- **People's data:** none is needed. Use made-up rows.
