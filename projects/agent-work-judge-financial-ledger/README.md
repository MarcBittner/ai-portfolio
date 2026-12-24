# Agent work judge: check AI-written financial code before it merges

AI agents now write much of the code behind financial reports. The risk is code that looks right, passes its own tests and is quietly wrong by a cent, leaks one customer's numbers into another's, or slows to a crawl on real volume. This demo is a small harness and a data-based Judge for one slice of that: the code that turns a ledger into a monthly profit and loss. All companies and figures are invented.

**Live:** see the link in the repository description.

## Try it (about three minutes)

1. **Small clean change.** The agent reads the module, writes a Decimal rollup, the Judge approves.
2. **Rounding drift.** The agent switches to floats. Every ordinary case passes; one cell is a cent off the reference. The Judge names the cell, the agent reads it and fixes it on the second attempt.
3. **Correct but too slow.** The same numbers, but a rescan per entry. Rejected on speed alone.
4. **Tenant leak.** One customer's rows show up in another's report. Blocked, security paged, no retry.
5. **Reaches outside the sandbox.** An environment secret and an outbound call. Tool calls are denied and the code is never run.
6. **Protected file.** Everything passes but the change edits the rounding policy. Held for a person.
7. **Three failed attempts.** The agent stops and hands its trace to the ledger owner.
8. Paste your own function into the Judge, or use the ledger buttons to see idempotent ingest and reconcile.

## What it covers

- **Agent instructions, tool access and isolation.** An `AGENTS.md`, an allow-list with held and denied tools, a separate process with an empty environment, memory and CPU limits and an import allow-list.
- **Recovery and human escalation.** Feedback goes back to the agent, two retries, then a named person. Protected paths always go to a person.
- **The Judge.** Five kinds of check per change: functional requirements, financial reference results to the cent, architecture rules, security (including tenant isolation) and performance.
- **A backend it protects.** FastAPI ledger service with idempotent, incremental intake; changed rows under an existing id are rejected; reconcile recomputes from rows and compares to the incremental totals.

## Why it is built this way

- **The Judge decides from data, not from the model's opinion.** Reference results come from an independent Decimal implementation.
- **Static rules run first.** Code that fails the security rules never executes.
- **Security failures are not retried.** A leak is not an attempt to improve.

## Run it

```bash
pip install -e ".[dev]"
uvicorn workjudge.api:app --reload      # http://127.0.0.1:8000
pytest -q
```

## Technical details

Python 3.11, FastAPI, pydantic. Candidate code runs through `sandbox_runner.py` in `python -I` with an empty environment, `RLIMIT_AS` 256 MB, `RLIMIT_CPU` 6 s and an 8 s wall timeout; only two sandboxes at a time, and at most 1 MB of output is read. Before any submitted line runs, the process gives up every system call except the 12 that computing needs (seccomp), so files, the network, new programs and other processes are refused by the kernel even if the code gets past the Python checks. Where that lock cannot be set, nothing runs: judging needs Linux on x86-64 or arm64. The AST pass rejects imports outside decimal, collections, itertools, math, typing, dataclasses, functools and operator, calls to eval, exec, compile, open, getattr and similar, and dunder attributes. Performance budget: 4,000 entries in 350 ms. Money is Decimal, rounded once, half-up. The ledger is in memory and shared by all visitors of the demo.
