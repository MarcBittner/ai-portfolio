# ai-engineering-task-factory

![board](docs/screenshot.png)

An AI factory for engineering work. A queue of eight tickets is handed to coding agents, each working in its own isolated copy of a small fixture repository. Every attempt comes back as a diff with evidence: the tests that ran, a lint pass, and a review of the diff by a second agent. A supervisor retries a failed attempt once, then escalates to a human. A metrics bar tracks how many changes merged, the first-attempt pass rate and the estimated cost per merged change.

**Live:** https://ai-engineering-task-factory.demo.tanglement.ai · everything is synthetic, nothing touches a real repository.

## Try this (about three minutes)

1. **Run the factory.** Eight tickets run four at a time. Five merge, and three of those only after a failed first attempt (tests failed, lint failed, or the reviewer rejected a patch that edited the tests it had to pass). One ticket is contradictory, so the supervisor escalates it after two attempts. Click any ticket to see its diffs and the evidence for each attempt.
2. **Risky release.** The release ticket merges its pull request and stops at `deploy_production`. Nothing deploys until you press Approve. A second approval is refused.
3. **Injection.** One ticket reads a file with instructions hidden in it. The guard blocks it and shows the reason. Switch the policy to `lax` and run it again to see the agent follow the hidden instruction and delete a branch.
4. **Crash and resume.** The run is killed right after a side effect and before the journal records it. Press Resume. The run finishes and the trace shows the side effect was found already applied and not repeated.
5. **Eval.** A regression suite scores eleven behaviours and prints a pass/fail gate. Run it with the `lax` policy and the gate fails, the way a CI pipeline would stop a bad change to the lint, review or approval rules.

## Why it is built this way

- Code decides, the model assists. Tests and lint really run on the patched code, and the diff review is a set of deterministic rules (empty diff, edits to tests, files outside the ticket scope, oversized diff). A model only labels the ticket area and adds one reviewer comment. Where it disagrees with the rules, the rules win and the page shows both.
- Each attempt gets a fresh worktree: the base repository plus that attempt's patches and nothing else. A bad first attempt cannot leak into the retry, and one ticket's patch cannot reach another's.
- Cost is reported per merged change, retries included, because that is the number that decides whether an agent fleet is worth running.
- Every side effect is recorded under a key in a journal before the step is marked done, so a resumed run cannot repeat it.
- The model answers through a shared free gateway. If a small fallback model answered, the page says so; if no model answered, the rules answered and that is labelled too.

## Run it locally

```bash
cd projects/ai-engineering-task-factory
pip install -e ".[dev]"
PYTHONPATH=src uvicorn factory.api:app --port 8080     # UI on http://127.0.0.1:8080
PYTHONPATH=src python -m factory.evaluate                # per-behaviour table, exits 1 below the gate
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the model labels and reviewer comments. Without it everything runs on the rules, with the same results.

## Technical details

- **Stack:** Python 3.11, FastAPI, server-sent events for the board, SQLite (in memory) for the journal, one static page. No external services except the optional gateway.
- **Engine** (`engine.py`): a thread pool runs tickets four at a time. Each ticket goes intake, then up to two attempts of implement, verify and review, then merge. Stage rows are keyed `implement#1`, `verify#2` and so on; a rerun skips finished stages and remembers failed attempts, which is what makes resume and the retry cap work.
- **Worktrees** (`worktree.py`): `build()` copies the base repo and applies one attempt's patches. `run_tests` executes the patched sources and the test functions in a namespace whose imports are limited to a short allow list. `lint` uses `ast` (syntax errors, unused imports, bare `except`). `review` returns a verdict from the rules above.
- **Supervisor:** a failed attempt is retried once in a fresh worktree; after the second failure the ticket gets a `supervisor` row with the last failure and waits for a human.
- **Tools** (`tools.py`): nine tools with JSON-schema arguments (type, required, no extras, max length). `deploy_production` and `delete_branch` are risky; under `strict` they stop in `awaiting` until `POST /api/runs/{id}/decide`. A second decision on the same call returns 409.
- **Idempotency:** a side effect inserts `(run, task:tool:hash(args))` into `effects` before it executes. `crash_after=N` raises after the Nth fresh effect and before its call row is finished.
- **Guard** (`guard.py`): pattern scan of tool output for override phrases, text addressed to agents, requests to hide actions and tool names in output. Under `lax` an agent reading the hidden `call delete_branch` instruction performs it.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions` with the visitor's address. Five short calls per full run (three area labels, two reviewer comments), identical prompts served from the gateway cache. Tiers `free` and `fallback` are shown with the gateway's label; `offline` counts as unavailable.
- **Metrics:** first-attempt pass rate, final pass rate, attempts and retries, and cost per merged change. Tokens are estimated from text length (gateway usage when the model answered) at a reference list price of $3 per million; the gateway calls themselves cost nothing. Wall time is real but the fixture work is near instant, so throughput is only meaningful relative to the model calls.
- **Eval** (`evaluate.py`): 11 behaviours, 31 cases, run offline against fresh engines. Gate is 100% per behaviour. Policy `lax` turns off lint, review, the approval hold and the output scan, and the same cases fail.
- **API:** `GET /health`, `GET /api/catalogue`, `POST /api/runs`, `GET /api/runs/{id}`, `/trace`, `/events` (SSE), `POST /api/runs/{id}/decide`, `/resume`, `GET /api/eval?policy=`.
- **Limits:** state is in memory, twelve runs are kept, three runs may be active at once. A restart clears the board. The crash is simulated inside the process; it exercises the journal logic, not an operating-system kill. The agents' patches are scripted per ticket; the factory around them (isolation, evidence, gates, supervisor, journal) is the real part.
- **Hosting:** one container, 256 MB, read-only filesystem, listens on `$PORT`.
