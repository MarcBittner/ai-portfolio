# Stem Job Cost Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stem-job-cost-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Bun](https://img.shields.io/badge/Bun-000000?logo=bun&logoColor=white)](https://bun.sh/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A music producer asks a service to split a track into its parts, such as drums and bass.
This app shows what happens behind that request: the job runs in steps, can lose a worker
partway, and ends with a line by line cost.

**Live demo: [stem-job-cost-desk.demo.tanglement.ai](https://stem-job-cost-desk.demo.tanglement.ai)**

The tracks and prices are invented. The audio is generated in code and nobody is billed.

![A finished job with its steps and cost lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stem-job-cost-desk/docs/main.webp)

## Try it

1. Press **Separate Night Drive into 4 stems**. The four steps turn green, cost lines appear and you can play each stem.
2. Press **Send the last request again (same Idempotency-Key)**. The same job comes back and nothing is billed again.
3. Press **Separate Glass Hats, GPU worker dies mid-run**. The first attempt fails after billing one GPU second, and the second attempt finishes.
4. On a finished job, press the button that probes delivery headers. You see a full download, a partial one (206) and a cached one (304).
5. Scroll to **3. Cost per request**. The table totals cost by kind, delivery included, and the line below it shows the cost per completed job.

## What it does

| Part | What it does |
|---|---|
| Submit a job | Sends a split or preview request with a new key, or resends the last one |
| Jobs | Shows the latest jobs with their steps, attempts and cost lines, and players for finished ones |
| Cost per request | Totals cost by kind, including delivery |

![The cost table after several jobs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stem-job-cost-desk/docs/after.webp)

## Why it is built this way

- **The same request key returns the same job.** A database constraint keeps the key unique, so a resubmit starts no new run. The limit: the body is not compared, so a reused key with a different, valid request still returns the first job.
- **A retry skips finished steps.** A finished step and its charges are saved in one transaction. The limit: the worker loss is simulated, and a restart of the server loses the jobs.
- **A repeated charge line is not written.** The ledger allows one row per job, kind and reference. The limit: delivery costs are kept as counters outside that ledger.
- **Stems are served for players.** They accept a single byte range and carry a content tag, so a repeat request can get a 304. The limit: audio is held in memory and exists only once a job has made it.

## Architecture

```mermaid
flowchart LR
  P[React page] --> H[Hono server]
  H --> J[Step runner]
  J --> D[(PGlite jobs, steps, ledger)]
  J --> B[(Audio in memory)]
  H --> B
  H --> D
```

## Stack

| Part | Used |
|---|---|
| Server | Hono on Bun |
| Page | React 19 |
| Database | PGlite, inside the server process, with Drizzle ORM |
| Input checks | Zod |
| Tests | Bun test |

## Run it

You need Bun.

```sh
cd projects/stem-job-cost-desk
bun install
bun test
bun run build
bun start
```

Then open http://localhost:8080.

## Technical details

- **Stand-ins:** the queue, workflow and object store are simple code inside the server.
- **Rates:** the prices are an assumption written in `src/cost.ts` and listed at `GET /api/rates`.
- **API:** `POST /api/jobs` needs an `Idempotency-Key` header of up to 80 characters. Also `GET /api/jobs`, `GET /api/cost` and `GET /health`.
- **Tests:** pricing, the audio file header, range reading, repeat keys, retry billing and delivery.
- **Not included:** real separation, a real queue, payments and sign-in.
