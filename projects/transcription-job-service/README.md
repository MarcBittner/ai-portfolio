# Audio and video files in, transcripts out

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://transcription-job-service-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A transcription company gets files in bursts: forty at once, then nothing for an hour. This app
queues the files, adds workers while the pile is large, and recovers when a worker dies halfway.

**Live demo: [transcription-job-service-demo.tanglement.dev](https://transcription-job-service-demo.tanglement.dev)**

The customers and files are invented. No speech is transcribed: the text is a placeholder.

![A batch of files being worked through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transcription-job-service/docs/main.webp)

## Try it

The demo has one queue for all visitors, so another person can change what you see.

1. Press **Reset**, then **Send 40 files**. The **Files waiting** count falls, and a chart draws waiting files and running workers.
2. While it runs, press **Crash a busy worker**. The message names the file it held. Click that name under **Files** to read its history: the crash and the later attempt.
3. When the batch ends, **Transcripts done** reads 39, **Repeat uploads ignored** reads 1 and **Need a person** reads 1. Press **Replace file and requeue**, and the last file finishes.
4. Set **Worker policy** to **Fixed 8 workers** and press **Send 40 files**. After it ends, choose **Fixed 2 workers**, wait until the running count shows 2, send again, and compare the rows under **Cost and speed by batch**.
5. Press **Measure write path**. It saves 600 passages one at a time, then in one statement, and shows both times.

## What it does

| Part | What it does |
|---|---|
| Controls | Sets the worker policy, sends a batch, crashes a worker, resets |
| Files waiting | Counts waiting and running files, workers, transcripts, batch repeats and parked files, with a chart |
| Needs a person | Lists parked files with their error, and a button to requeue |
| Cost and speed by batch | Time, peak workers and an example cost for each batch |
| Write path | Times two ways of saving a long transcript |
| Files | Filters the list and opens one file's history and transcript |

## Why it is built this way

- **The database is the queue.** A worker claims a row with `FOR UPDATE SKIP LOCKED`, so two claims made at the same moment take different files. There is no separate broker.
- **A claim is a lease with a number on it.** A dead worker stops renewing and the file is taken again. If another worker has taken the file, the late one holds an old number and its write is refused. The file may still be processed twice.
- **Uploads carry a key.** A valid repeat with the same key returns the first job until **Reset**, even if its details differ. A full queue refuses it first.
- **Autoscale counts minutes of audio.** Its target is worked out from the minutes in unfinished files, between 1 and 8 workers. A two hour hearing weighs more than a two minute clip.

![History of a file after a worker crash](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transcription-job-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Go HTTP API]
  A --> D[(PostgreSQL jobs, transcripts, events)]
  S[Autoscaler] --> W[Worker goroutines]
  D --> S
  W <--> D
  W --> E[Simulated engine]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Go 1.22 with `net/http` and pgx |
| Data | PostgreSQL |
| Page | React and TypeScript built with Vite |
| Speech engine | An `Engine` interface with a simulated version |
| Tests | Go tests against a real PostgreSQL, and a Vitest test |

## Run it

Needs Go 1.22, Node 22 and an empty PostgreSQL database. The app clears its own tables each time it starts.

```bash
cd projects/transcription-job-service
export DATABASE_URL=postgresql://user:password@localhost:5432/transcripts
cd web
npm ci && npm run build && npm test
cd ..
go test ./...
go run .   # http://localhost:8080
```

## Technical details

- **API, main routes:** `POST /api/jobs` with an `Idempotency-Key` header, `GET /api/state`, `GET /api/jobs/{id}`, `GET /health` and `GET /metrics` in Prometheus text format.
- **Retries:** a failed attempt waits longer before the next one. A failure on the third attempt or later parks the file. A crash uses up an attempt but does not park it.
- **Limits:** `POST /api/jobs` takes 1 to 240 minutes for a file, and refuses a new job when it sees 200 unfinished. **Send 40 files** has no such check. The page reads the first 500 jobs, so press **Reset** before a thirteenth batch.
- **Cost:** $0.90 per worker hour is an example price. One second here stands for one minute of fleet time.
- **Tests:** they cover repeated uploads, claims by eight workers at once, an expired lease, a stale write, requeue, sizing, a batch with a crash, the batched write and API input. Without `DATABASE_URL` the database tests are skipped. With it, they empty the tables.
- **Not included:** real transcription, file upload, sign in, separate tenants, more than one service instance, alerting. Workers are goroutines in one process.
