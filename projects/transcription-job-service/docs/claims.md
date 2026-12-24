# Claims

- "The database is the queue." | store.go:117 | go test ./... passed against PostgreSQL 16 (TestConcurrentClaimsNeverShareAJob)
- "A claim is a lease with a number on it." | store.go:156 | go test ./... passed (TestExpiredLeaseMovesTheJobAndFencesTheOldWorker); live: Crash a busy worker, batch finished
- "Uploads carry a key." | store.go:100 | local run: POST /api/jobs twice with key k1 and different file gave 201 then 200 with the first job
- "Autoscale counts minutes of audio." | pool.go:40 | go test ./... passed (TestAutoscalerFollowsBacklogWithinBounds)
- "Needs a person | Lists parked files with their error, and a button to requeue" | store.go:194 | live: parked file history showed three failed attempts
- "When the batch ends, **Transcripts done** reads 39, **Repeat uploads ignored** reads 1 and **Need a person** reads 1." | pool.go:355 | live: after Reset and Send 40 files the counters read 39, 1, 1; requeue made 40
- "It saves 600 passages one at a time, then in one statement, and shows both times." | server.go:178 | live: 423.7 ms and 2.8 ms shown
- "Its target is worked out from the minutes in unfinished files, between 1 and 8 workers." | pool.go:46 | read DefaultConfig and desiredWorkers; go test passed
- "$0.90 per worker hour is an example price." | pool.go:38 | read
- "The app clears its own tables each time it starts." | main.go:25 | read; local run started and served /health
- "The page reads the first 500 jobs, so press **Reset** before a thirteenth batch." | store.go:206 | read: LIMIT 500; 13 batches of 40 is 520

## Not run

- `go run .` was run as a built binary (`go build`, then start) with the same folder and database.

## Pictures

pending

## Unsure

none
