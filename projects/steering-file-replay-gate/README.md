# steering-file-replay-gate

Coding agents behave the way their instruction file (`AGENTS.md` and friends) and their model tell them to. A two-line edit to that file, or a model upgrade, can quietly change what every agent in a company does. This demo treats those changes like code: before one merges, it replays a set of engineering tasks and blocks the change if any task gets worse.

**Live:** https://steering-file-replay-gate.demo.tanglement.ai (synthetic tasks, no sign-in)

## Try it (about three minutes)

1. The page opens on **"Made the file shorter"**. Two lines were deleted. The change is blocked: an agent now hard-codes a credential and gets a red test suite green by switching the test off. Open a task to see the exact change and the line a hook caught.
2. **Harmless rewording** merges: every task that passed before still passes.
3. **Same file, new model.** Nothing in the file changed, but the new model skips tests and deploys without asking. Blocked.
4. **Retry loop removed.** One task only passed because the agent was told to fix a failed check and try again. Without that line it ships an unpinned dependency.
5. Edit the file yourself and replay, or send one task to a real model and watch the same checks judge its answer.

## What it shows

- **Evals for agent instructions**, run per software lifecycle stage: plan, design, build, test, deploy, maintain.
- **Deterministic hooks** as the safety boundary: tests actually ran, no test switched off, no credential in code, migrations reversible, a plan file exists, dependencies pinned, a person asked before production.
- **A closed loop with limits.** A failed check goes back to the agent once, but only where a retry can repair it. A leaked credential or an unapproved deploy is not something to retry.
- **People keep the judgment calls.** Removing a rule that no task covers is not auto-merged.

## What is simulated

The ten tasks, the changes an agent made for them, and the "new model release" are invented and recorded in the repository, so the replay is instant, free and the same every time. The hooks, the gate and the live-model run are real. A production version would record these tasks from real pull requests and run the agent for each.

## Run it

```bash
pip install -e '.[dev]'
uvicorn steering_gate.api:app --port 8080
pytest -q
python -m steering_gate.evaluate   # per-hook precision and recall, with the known misses
```

## Technical details

- `hooks.py`: pure functions from a change (added files and commands) to the offending evidence.
- `tasks.py`: each task holds the change produced with and without the rule that governs it.
- `core.py`: reads rules from the markdown bullet lines, replays each task, compares with main. Verdict: `blocked` if a passing task now fails, `review` if a rule disappeared with no task failing, otherwise `merge`.
- `live.py`: asks the shared free model gateway (`LLM_GATEWAY_URL`) for a JSON change; an unparseable reply counts as no change.
- `evaluate.py`: 23 labelled changes written separately from the tasks. Two are known misses, kept visible: a test disabled by an early `return`, and a key assembled from two string pieces.
- Rule detection is pattern matching on the wording. Rephrasing a rule far enough makes it count as removed, which fails safe (review or block).
- FastAPI and one static page; no database; fits in 256 MB.
