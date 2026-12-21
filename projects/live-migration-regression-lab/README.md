# live-migration-regression-lab

Moving a running virtual machine from one host to another (live migration) fails in two ways. A rare race in
the kernel loses a memory write, so the guest resumes on stale pages. Or the pause at the end of the move
grows a long tail and breaks the downtime limit. Both show up late, on a customer's hardware, unless a
harness hunts for them. This lab is that harness in small: it searches every ordering of a kernel race,
runs a matrix across kernel builds, measures downtime percentiles and names the code path behind the tail,
then writes the design note a kernel engineer would hand to the team.

Live: <https://live-migration-regression-lab.demo.tanglement.ai>. The kernel builds, the workloads and every
constant are a model with fixed numbers. Nothing here measures real hardware.

## Try it (about three minutes)

1. Press *Run the matrix*. Five kernel builds, two correctness cases. The oldest build fails both; the
   newest two pass. Each cell says how many of the possible orderings corrupt memory.
2. Press *show reproducer* on a failing cell. The table is the shortest failing ordering, step by step,
   ending with the source and destination pages disagreeing.
3. Under section 2 leave the database workload and the oldest build, press *Measure 400 migrations*. You
   get p50, p99 and p99.9 downtime against the limit, and which phase grows most in the slowest 1%.
   Switch to the newest build and run again: the dirty ring removes the memory-size scan.
4. Press *Write the design note*. The problem, evidence, correctness finding and validation plan are
   filled from the numbers you just saw.

## Why it is built this way

- **Exhaustive, not random.** A stress test hits a one-in-ten ordering by luck. Enumerating all
  interleavings of the two actors finds it every time and gives the shortest reproducer.
- **One failing build is a build matrix problem.** Backports land in different enterprise releases, so
  the answer is a table of builds against cases, not a single pass or fail.
- **Tail, not average.** The report is p50, p99, p99.9 and a comparison of the slowest 1% against the
  median half, which points at a path (`kvm_vm_ioctl_get_dirty_log`, the `mmu_lock` hold, device state
  save) instead of at "slow".
- **No model calls.** The core is deterministic code, so results are the same on every run.

## Technical details

- Python 3.11, FastAPI, no database; state is rebuilt from code on start.
- `races.py`: two actors as lists of steps over a shared page state; `interleavings` yields all C(n,k)
  orders; invariant is source equals destination after the final round. Cases: dirty log cleared after the
  copy (1 of 10 orders corrupt), device DMA after the final copy (no quiesce).
- `perf.py`: pre-copy loop (rounds until the dirty remainder fits the downtime limit), hot-set dirtying
  model, seeded jitter and `mmu_lock` stalls, 400 runs per cell.
- `builds.py`: per-build flags and constants (bitmap scan vs manual protect vs dirty ring).
- Endpoints: `/health`, `/api/meta`, `/api/matrix`, `/api/race/{case}/{build}`,
  `/api/perf/{workload}/{build}`, `/api/paper/{workload}/{build}/{case}`.
- Tests: `pytest` (ordering counts, build verdicts, determinism, percentile order, endpoints); `ruff`.
- Container: `Dockerfile`, port `$PORT`, 128 MB.
