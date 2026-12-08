# notebook-kernel-pool-tuner

**Live:** https://notebook-kernel-pool-tuner.demo.tanglement.ai

Every user of a notebook product gets their own kernel: a process that holds their variables between cells. Left alone, kernels pile up, one heavy cell can eat a node, and a pool sized for the busiest hour burns money all night. This demo shows both halves of that problem working together.

1. **Live kernels.** Real per-user kernels with a memory limit, a per-cell timeout, refused network and file access, and an idle reaper. You can watch one get created, killed or reaped.
2. **Pool tuning.** A replay of a day of synthetic demand (kernel starts, idle gaps, memory spikes) against three settings: idle timeout, warm-pool size and per-kernel memory limit. A model proposes settings; the code replays them and accepts or rejects with the reason.

## Try it (about three minutes)

1. On **Live kernels**, press *Set a variable*, then *Use it*: the second cell prints 42, because the kernel kept its state.
2. Press *Allocate 1 GB* (memory limit reached, the kernel survives), *Open a socket* and *Write outside scratch* (both refused), then *Infinite loop* (killed at the timeout). Run *Use it* again: the variable is gone, a new kernel started.
3. Run *Set a variable* and wait for the "reaped in" counter to hit zero. The pool events list shows the reap; *Use it* now fails.
4. On **Tune the pool**, read the *Today* column: the current policy misses the start-time target and costs the most. Press **Ask the advisor**. The shared model's one-line proposal is shown with the tier that answered, then replayed and judged.
5. Set the idle timeout to 2 and press *Replay*: cheaper, but users lose their state too often, so the targets fail.
6. On **Eval**, see the optimiser against today's policy for three workloads and the proposal gate on nine labelled proposals.

## Why it is built this way

- **Code decides, the model proposes.** The model never sets the pool. Its reply is parsed, clamped to bounds, replayed, and judged against fixed targets. An unparsable reply, an out-of-range one, or one that fails a target is shown as such.
- **The best answer is computed, not guessed.** 240 policies are replayed per workload, so a model proposal is reported as a percentage above the cheapest policy that meets the targets.
- **Honest tiers.** If the gateway answers from its offline tier there is no proposal to judge, and the page says so and shows the code's best policy instead. The tier and model name appear next to every model answer.
- **Limits are real.** The kernel is an operating-system process with an address-space limit, a file-size limit, and an audit hook that refuses sockets, subprocesses and writes outside its scratch directory. This is a policy layer, not a security boundary: production would run each kernel in its own container or microVM.

## Run it

```bash
cd projects/notebook-kernel-pool-tuner
pip install -e ".[dev]"
uvicorn kpool.api:app --port 8080     # http://127.0.0.1:8080
pytest -q
```

`LLM_GATEWAY_URL` enables the model advisor; without it everything else runs. `KPOOL_TTL_S` (default 30) and `KPOOL_MAX` (default 5) set the live reaper timeout and pool size.

## Technical details

- **Kernels** (`kernels.py`, `kernel_child.py`): one `python -I` subprocess per user in its own session, `RLIMIT_AS` 256 MB, `RLIMIT_FSIZE` 1 MB, 64 file descriptors, a PEP 578 audit hook denying `socket.*`, `subprocess.Popen`, `os.system`, fork/exec and writes outside a per-kernel scratch directory. A timed-out cell kills the process group and removes the scratch directory. A reaper thread drops kernels idle longer than the TTL; the pool is capped and rejects with 429 when full.
- **Replay** (`sim.py`, `traces.py`): three deterministic one-day traces (150, 230 and 100 sessions). Each session is a list of active minutes and one memory spike. Kernel intervals follow from the idle timeout; a spike above the limit kills and restarts the kernel; warm pods refill at 3 per minute up to the pool size. Nodes are `ceil((live + warm) x limit / 14,000 MB)` per minute at a fixed hourly price, capped at 24. Cost uses `math.fsum`.
- **Targets**: at least 80% of starts under 5 s (warm 2 s, cold 30 s), at most 2% of sessions OOM-killed, at most 0.35 lost states per session, no start waiting for capacity.
- **Advisor** (`advisor.py`): a 40-token reply of the form `idle_ttl_min=N warm_pool=N mem_limit_mb=N`, parsed with a regex, clamped to bounds, replayed, and judged: accepted only if it meets every target and costs less than today's policy.
- **Eval** (`evaluation.py`): optimiser saving at least 25% on each workload, and nine labelled proposals the gate must classify as accepted, rejected or unparsable. Runs offline.
- **API**: `/health`, `/api/state`, `/api/replay`, `/api/advise` (code search, a pasted reply, or a model job polled at `/api/job/{id}`), `/api/kernel/run`, `/api/kernel/state`, `/api/eval`, `/api/metrics`.
- **Deploy**: 384 MB, non-root, read-only root filesystem; kernel scratch directories live under `/tmp`.
- **Data**: traces are synthetic and fictional; nothing here comes from a real service.
