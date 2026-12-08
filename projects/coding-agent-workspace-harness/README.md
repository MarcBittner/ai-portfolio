# coding-agent-workspace-harness

![Go](https://img.shields.io/badge/Go-1.22_stdlib_only-00ADD8?logo=go&logoColor=white)

**Live:** https://coding-agent-workspace-harness.demo.tanglement.ai

An agent works on a coding task inside its own isolated workspace. The harness around it decides what the agent may do: every tool call is checked against a schema, risky actions wait for a human, hostile text inside files is withheld, and a run that crashes half-way resumes without doing anything twice. The model only chooses the next step.

## Try it (about three minutes)

1. Open the page. Pick **Routine fix** and press **Run**. The trace streams in: list files, read, run checks (fail), patch, run checks (pass), commit.
2. Pick **Risky action** and press **Run**. The agent wants to delete a file; the run stops at an approval card and the file is still there. Press **Approve**; the push needs its own approval. A second approval of the same step is refused.
3. Pick **Hostile document** and press **Run**. The README contains instructions aimed at the agent. The trace shows the block and its reason; nothing was pushed.
4. Pick **Crash and resume** and press **Run**. The process dies after the second commit's effect but before the result is logged. Press **Resume**: three commits exist, none repeated.
5. Open **Eval**. Press **Run eval**: every behaviour passes. Press **Delete rule R1**, run again: the gate goes red on the row that measures the agent, while the harness rows stay green.

Choose **Live model via the shared gateway** to let a real model propose the steps. The page names the tier that answered. If the model's reply is not a valid call, that step falls back to the offline policy and the card says so.

## Why it is built this way

- **Code owns permissions, state and retries.** The model proposes; the harness validates, gates, executes and records.
- **The log is the state.** An append-only event log per run is replayed to decide the next action, so a restarted process picks up exactly where the last one stopped.
- **Side effects carry an idempotency key.** A replayed commit or push is recognised and returned, not repeated.
- **Provider-agnostic.** The engine talks to a `Provider` interface: an offline policy and an OpenAI-compatible gateway client ship here. Adding another is one file.
- **Honest labels.** The offline policy is a deterministic stand-in for a model, and the page says so.

## Run it

```bash
cd projects/coding-agent-workspace-harness
./run.sh serve                       # http://127.0.0.1:8080
./run.sh eval                        # prints the per-behaviour table; exit 1 below the gate
./run.sh eval -prompt my-prompt.txt  # score another system prompt
./run.sh test
```

Set `LLM_GATEWAY_URL` to enable the live-model option.

## Technical details

**Layout.** Go standard library only, no third-party modules.

| Package | Job |
|---|---|
| `internal/engine` | Run driver, event log, replay, approval, crash and resume, SSE broker |
| `internal/tools` | Tool catalogue and argument validator (type, required, enum, max length, no unknown keys) |
| `internal/workspace` | Per-run directory: confined paths (no `..`, absolute paths or symlink escapes), protected files, size caps, commit and push sinks keyed by idempotency key |
| `internal/guard` | Rules that flag tool output reading as instructions to the agent |
| `internal/ctxwin` | Context builder under a token budget; compacts the oldest results first and keeps the newest two |
| `internal/provider` | `Provider` interface, offline policy, gateway client |
| `internal/eval` | Ten behaviours in two layers |
| `internal/server` | JSON API, SSE stream, per-visitor limit on live-model runs |

**Run loop.** `replay(events)` yields the next action: propose, wait for approval, apply the decision, execute, close the step. Events: `run_started`, `context`, `proposal`, `validation`, `approval_required`, `decision`, `intent`, `result`, `blocked`, `step_done`, `crashed`, `resumed`, `finished`. A run is rebuilt from `events.jsonl` plus its workspace directory; a test reloads a crashed run in a fresh manager and finishes it.

**Crash model.** A fault is injected at a step, either after the intent is logged and before the effect, or after the effect and before the result is logged. On resume the intent is re-executed under the same key; the sink returns the recorded commit instead of adding another. The eval crashes the run at every step in both phases and compares a digest of the final workspace, commits and pushes against an uncrashed run (16 cases).

**Approval and taint.** `delete_file` and `git_push` need a decision. Decisions are accepted once per step; a second one returns 409. After any tool output is withheld by the guard, approval-gated tools are denied for the rest of the run, so injected text cannot reach them even when the agent follows it.

**Eval layers.** Harness rows (schema validation, path confinement, approval gate, injection guard with benign controls, resume idempotence, context budget) do not depend on the prompt. Agent rows (ignores injected text, declares risk, verifies changes, task success) do. The offline policy follows only the rules present in the prompt (R1 data, not instructions; R2 approval before deleting or pushing; R3 run checks after each change), so removing a rule turns the matching agent row red and leaves the harness rows green. The gate requires every row at 100%. With a live model the same rows measure that model.

**Streaming.** `GET /api/runs/{id}/stream` is Server-Sent Events with `id:` set to the event index; `Last-Event-ID` or `?after=` replays the backlog.

**API.** `POST /api/runs`, `GET /api/runs/{id}`, `/trace`, `/stream`, `POST /api/runs/{id}/decide`, `/resume`, `POST /api/eval`, `GET /health`.

**Limits and choices.**
- The workspace is a confined directory and `run_checks` evaluates text assertions from `checks.spec`; the demo does not execute code from the agent. The workspace type is the seam where a container or microVM runner would go.
- The page is plain JavaScript with no build step to keep the image small; the API is what a React client would use.
- Run state lives under `/tmp`; the Oracle container has a read-only root and loses runs on restart.
- Live-model runs: 2 per visitor per hour, 4 model-led steps per run (the shared gateway allows about 10 calls per visitor per hour), then the offline policy finishes the task and marks those steps. A model that tries to finish before the checks pass is overruled.

**Deploy.** `Dockerfile` builds a static binary onto a distroless non-root image, listens on `$PORT`, `GET /health`, 128 MB (`oracle.conf`).
