# transcription-job-service

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://transcription-job-service-demo.tanglement.dev

![transcription job screen](docs/screenshot.png)

A company that turns recordings into text gets them in bursts: forty files can arrive at once, then nothing for an hour. This service queues each file, adds workers while the pile is large and removes them when it is gone. If a worker dies halfway through a file, another one picks it up and the transcript is saved once. A file that keeps failing is set aside for a person. The customers, files and transcripts are invented, and no speech is really transcribed.

## Try it

1. Press **Reset**, then **Send 40 files**. **Files waiting** falls as the workers take files, and the chart draws both lines.
2. While it runs, press **Crash a busy worker**. The message names the file the worker was holding. Click that name under **Files**: the history shows the crash, a second attempt on another worker, and one saved transcript.
3. When the batch ends, **Transcripts done** reads 39, **Repeat uploads ignored** reads 1 and **Need a person** reads 1. Press **Replace file and requeue** and the last file finishes.
4. Set **Worker policy** to **Fixed 8 workers** and press **Send 40 files**, then do the same with **Fixed 2 workers**. **Cost and speed by batch** shows time, cost and the price of leaving each fleet idle.
5. Press **Measure write path**. It saves 600 passages one at a time and then in one statement, and shows both times as measured.

## Why it is built this way

- **The database is the queue.** Workers claim a row with `FOR UPDATE SKIP LOCKED`, so two workers never take the same file and there is no second system to keep in step with the data.
- **A claim is a lease with a number on it.** A dead worker stops renewing and the file is taken again. A slow worker that comes back holds an old number, so its write is refused.
- **Uploads carry a key.** Sending the same upload twice returns the first job instead of paying to transcribe it again.
- **Workers follow the backlog in minutes of audio, not in file count.** A two hour hearing is more work than a two minute clip. Shrinking only removes idle workers, so it never interrupts a file.

## Technical details

Stack: Go 1.22 with `net/http` and pgx, PostgreSQL, React and TypeScript built with Vite. One container holds all of it.

- `store.go` holds the queue, leases, retries with backoff and the dead letter state.
- `pool.go` holds the workers, the autoscaler and the per batch timing and cost.
- `engine.go` is the `Engine` interface, where a speech-to-text model would plug in. The one here only waits in proportion to the length of the file and returns placeholder passages.
- `writes.go` has the batched insert and the row by row version it is measured against.
- API: `POST /api/jobs` with an `Idempotency-Key` header, `GET /api/state`, `GET /api/jobs/{id}`, `GET /health` and `GET /metrics` in Prometheus text format.

Tests run against a real PostgreSQL: repeated uploads, eight workers claiming at once, a lease that expires, a stale write, three failures and a requeue, the sizing rule, a whole batch with a crash, and input checks on the API.

Not included: real transcription, file upload and storage, sign in, separate tenants, more than one service instance, and alerting. Workers are goroutines in one process, not separate machines, and the price per worker hour is an example. Everyone who opens the demo shares one queue.

Run it:

```bash
cd projects/transcription-job-service && docker build -t transcription-job-service . && docker run --rm -p 8080:8080 transcription-job-service
```
