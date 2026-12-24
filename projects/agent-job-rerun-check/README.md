# Agent Job Rerun Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-job-rerun-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![Laravel](https://img.shields.io/badge/Laravel-FF2D20?logo=laravel&logoColor=white)](https://laravel.com/)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A coding agent writes a background job for a shop. The tests are green. Then a worker dies halfway, the
queue runs the job again, and a merchant pays twice. This page reads the job before it is merged and
shows what would happen twice, or never.

**Live demo: [agent-job-rerun-check-demo.tanglement.dev](https://agent-job-rerun-check-demo.tanglement.dev)**

The jobs, the shop and the supplier are invented.

![The first try, with the verdict, the marked code and the table of crashes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-job-rerun-check/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The verdict is **Do not merge**: if the worker dies after line 24, the supplier gets the order twice. Press another row of the table and its two runs appear step by step.
2. Press **Run it for real**. The app executes this job with SQLite and a pretend supplier, breaks it in the same 6 places and counts what arrived. The counts match the table.
3. Press **Show the next try**, then **Review this version**. It has a transaction and an idempotency key and looks safer. The transaction undoes the charge but not the order, the key is new on every try, and `chunk()` skips 300 of the 600 orders.
4. Press **Third try**. Only a second mail is left. Under **Tables, rows and indexes**, change `unique order_id` to `index order_id`: two workers now charge twice.
5. Press **Paste a job** and review your own class. **Copy the message** gives you the text to send to your agent.

## What it does

| Part | What it does |
|---|---|
| Verdict | Merge or not, and the first reason |
| The code | The class, with a mark on each line that has a finding |
| Crash table | One row per crash, refusal or second worker, one column per outside effect |
| What to correct | Each finding, why it hurts and what to ask for |
| Your numbers | Orders waiting, speed, timeouts, tables and indexes |
| Message for the agent | The findings, and what must hold when the work is done |

## How the AI is kept honest

- **Its rewrite goes through the same review.** With `LLM_GATEWAY_URL` set, a model writes a corrected job. The rules read it like the first version, and the page lists what failed. A passed review is no promise: the rules know a limited set of Laravel calls.
- **Dropping a charge does not count as a fix.** The rewrite is compared with the original. An order, row or mail that is gone fails the check. It compares
  names, not amounts.
- **The reader sees who wrote it.** Without a model, or when it does not answer, the samples show a stored next try and the page says so. For your own code it says that no code was written.
- **Code it does not understand is not cleared.** A `switch`, raw SQL or an unknown service gives the
  verdict **Not fully read, so not cleared** and names the line. The limit: a second call on a line that already has a known step can slip through.
- **The table is tested against real runs.** The tests break the 5 samples in Laravel and compare the counts. Your code is read, not run, so it has no such proof.

![The second try, where the transaction is rolled back but the supplier has the order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-job-rerun-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Vue page] -->|code and numbers| L[Laravel]
  L --> R[Reader: PHP into steps]
  R --> S[Simulator: break, run again, count]
  S --> F[Findings and message]
  L -->|samples only| K[Bench: real run in SQLite]
  L -->|optional| M[Model]
  M --> R
  F --> B
```

## Stack

| Layer | Choice |
|---|---|
| API | PHP, Laravel |
| Reading code | `nikic/php-parser` |
| Page | Vue, TypeScript, Vite |
| Real runs | SQLite in memory |
| Tests | PHPUnit, Vitest |

## Run it

Needs Docker.

```bash
docker build -t agent-job-rerun-check .
docker run -p 8080:8080 agent-job-rerun-check
```

## Technical details

- **Privacy:** the server stores no code. Your browser tab keeps it until you close the tab. With a model connected, **Ask the model for a rewrite** sends the code there.
- **What it reads:** Eloquent and `DB::table()` calls, `Http`, `Mail`, transactions, `chunk()` and its kin, `try`, `if`, and the class's own helper methods. What it does not understand is listed under the table.
- **What it assumes:** one order at a time, a failed injected service throws, and the other side honours a stable key. An `if` it cannot decide takes the way that goes on working, and the page names it.
- **Time:** calls and queries multiplied by your numbers. It is an estimate, not a measurement. A test runs 600 real orders and compares the number of queries.
- **Model settings:** `LLM_GATEWAY_URL`, `LLM_GATEWAY_KEY` and `LLM_MODEL`, for an OpenAI-compatible address.
- **Limits:** 60 KB of code and 60 steps per job. Listeners, observers and model events are not followed.
- **Not included:** other languages, reading a repository, sign-in.
