# Time-series storage lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small columnar time-series storage engine in Go, with the parts a database team argues about: flushing writes into immutable segments, compacting them, answering time-range queries, and finding two production-style faults (a memory leak and a compaction stall) from measured numbers.

**Live:** https://tsdb-compaction-lab-demo.tanglement.ai · synthetic metrics only, state lives in memory and resets on restart.

## Try this (about three minutes)

1. **Write a batch** two or three times. Each flush becomes a segment; the state panel shows encoded bytes against the raw size of the same points.
2. **Query the newest range.** Read how many segments were touched and how many were skipped by their time range, without being decoded.
3. **Compact.** Segments of one level merge into the next; late corrections written for the same timestamp collapse to the newest value. Read the duplicates resolved and the write amplification that cost.
4. **Reproduce the leak, apply the fix, run it again.** 300 distinct queries against an unbounded result cache keep every scanned buffer alive (about 17 MB of heap); a bounded LRU holds about 1.7 MB.
5. **Reproduce the stall, apply the fix, run it again.** Compaction that merges while holding the write lock blocks every query behind it for the length of the merge; merging on a snapshot and taking the lock only to swap the segment list keeps queries at about a millisecond.

The page ends with a table of requirements and the design choice, and the cost of that choice, behind each.

## Why it is built this way

- **Columns, not rows.** Each series in a segment stores timestamp deltas and the XOR of consecutive values as varints, so a steady metric costs a few bytes a point.
- **Segments are immutable and carry their time range.** A query prunes by range first; compaction is the only thing that rewrites data.
- **Newest write wins.** The same rule applies in queries and in compaction, so a late correction is visible at once and physically replaces the old value later.
- **The faults are switches, the measurements are real.** Heap is read from the Go runtime after a forced collection; query latency is timed while a real compaction runs. Nothing is simulated except the choice of the faulty code path.

## Technical details

Go 1.22, standard library only. `internal/engine` holds segments, encoding, query and compaction; `internal/web` the JSON API and the single-page UI. Tests cover newest-write-wins through compaction, segment pruning, retention, compression of a steady series, the bounded versus unbounded cache, and lock hold time in both compaction modes. Run: `go test -race ./... && go run ./cmd/server`.
