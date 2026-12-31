# Collective Bring-up Bench

Live demo: https://collective-bringup-bench.demo.tanglement.ai

A report says an allreduce returns wrong numbers, or got slow. The bench runs the same collective, checks the result on every rank, draws a per-rank timeline, finds the smallest run that still fails and writes an issue draft. The engine is C++20. The reports, defects and fabric speeds are made up.

## What it does

- **Four allreduce schedules:** ring, recursive doubling, Rabenseifner and binomial tree, each as rounds of point-to-point messages.
- **Data check:** the schedule moves real 64-bit integers between per-rank buffers. Every rank must end with the exact sum.
- **Two seeded defects:** chunking that drops the remainder, and a schedule that never returns the result to the extra ranks.
- **Smallest failing run:** searched over 2 to 16 ranks and 1 to 64 elements.
- **Timing model:** eager and rendezvous sends, per-link bandwidth, copy and add costs, one slow link or one late rank.
- **Findings from the trace:** the slow or late rank is named from the recorded messages, without reading which defect was set.
- **Tuning table:** each algorithm from 8 B to 16 MiB; one that returns wrong data is never picked.

## API

| Request | Answer |
|---|---|
| `GET /api/run?algo=ring&ranks=8&bytes=8008&fault=remainder` | data check, modelled time, trace findings |
| `GET /api/sweep?ranks=8` | modelled time per algorithm and size |
| `GET /health` | `{"ok":true}` |

Other parameters: `eager` (bytes), `bad_rank`. A wrong input answers 400 and names the field.

## Run

Build the `Dockerfile` and run the image; it listens on `PORT` (8080). The `test` stage builds with AddressSanitizer and UndefinedBehaviorSanitizer and runs the tests:

```
docker build --target test .
```

## Limits

- Times come from a model with made-up link figures. Nothing was measured on a fabric, and no MPI, CCL or libfabric code runs here.
- Allreduce on integers only. No GPUs, no multiple rails, no congestion.
- The data check shortens buffers above 4,096 elements, keeping the same remainder.
