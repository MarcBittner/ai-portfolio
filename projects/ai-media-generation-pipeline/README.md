# ai-media-generation-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)

The backend of an AI filmmaking tool, small enough to read in an afternoon. You describe a scene; a model plans the shots; you review and edit the plan; an async job pipeline sends each shot to a mock image or video provider, retries failures, falls back when a provider is down, and shows live progress on a storyboard canvas. An observability tab shows queue depth, latency, retries, cost and circuit-breaker state.

**Live:** https://ai-media-generation-pipeline.demo.tanglement.ai (always on). The image and video providers are simulated (deterministic latency, failures and storyboard frames); the planner model is real.

![canvas with a degraded fallback render](docs/screenshot.png)

## Try this (about 3 minutes)

1. **Open the page.** Studio A already has a finished storyboard. Each card shows the provider, latency, cost and retries.
2. **Plan a scene.** Press guided input **1** and wait for the plan (a few seconds when the model answers; up to 30 s when the shared CPU model is busy, after which the rule planner answers and the page says so). A chip names who planned it. Edit a shot, press *undo last edit*, then **Reject** and **Reopen**.
3. **Render.** Press **Approve & render**. Cards move queued, running, succeeded live. **Regenerate** a card, then restore version 1 from its drop-down.
4. **Break a provider.** Press guided input **2**: the video provider is taken down. Jobs retry, the breaker opens, and the motion shots finish on the image provider marked **degraded**. Open **Observability** to see the breaker, the retries and the spend.
5. **Refusals and boundaries.** Press guided input **3**: the guard refuses it before any model call and writes an audit row. On the **Boundary** tab run the checks: another workspace gets 404, a viewer gets 403, an over-budget plan gets 402.
6. **Eval.** The **Eval** tab shows planner accuracy and a reliability run under injected faults, with a regression gate.

## Why it is built this way

- The model proposes; code decides. The model turns a scene into shot lines. Code parses them, clamps every field, caps the shot count, screens the text, and drops anything invalid. If the model is down, busy or unusable, a rule planner takes over and the label changes.
- Money is written once. A job's output and its charge are saved in one transaction, keyed by output id, so a replayed completion cannot bill twice. Failed jobs cost nothing.
- Providers fail on purpose. Latency and faults are functions of (job, attempt), so every run reproduces. Retries use backoff; three consecutive failures open a per-provider breaker; the fallback chain is explicit and its outputs are marked degraded.
- Every change is reviewable and reversible: plans can be edited, undone, rejected and reopened; a regeneration adds a version and the previous one can be restored; each of these writes an audit row.
- Tenants are isolated. A workspace token scopes every read; records in another workspace answer 404.

## Run locally

```bash
cd projects/ai-media-generation-pipeline
pip install -e ".[dev]"
PYTHONPATH=src uvicorn mediagen.api:app --port 8080
PYTHONPATH=src python -m mediagen.evals --write   # prints the eval, writes eval-report.md, exit 1 below the gate
pytest -q
```

Set `LLM_GATEWAY_URL` to plan with a model through the shared gateway. Without it, the rule planner is used. `MEDIAGEN_SPEED=0` removes all simulated waiting.

## Technical details

- **Stack:** Python 3.11, FastAPI, asyncio, SQLite (in memory, rebuilt on start), server-sent events, a single static page with no build step. Container: non-root, `$PORT`, `GET /health`, 256 MB.
- **Pipeline** (`pipeline.py`): a priority queue and four workers; per-provider semaphores; up to three attempts per provider with 250/700 ms backoff; a per-provider breaker that opens after three consecutive failures and probes again after four skipped dispatches or 15 s; fallback chains `motion: kinetic-video -> lumen-image`, `still: lumen-image -> sketch-image`; cancellation checked before every attempt; each state change emitted to a per-workspace SSE stream and stored as an event.
- **Providers** (`providers.py`): latency is a hash of provider, job and attempt; faults come from a per-provider rate plus a visitor-set mode (`down`, `slow`) that heals itself after 90 s; the frame is an SVG derived from the shot text.
- **Planner** (`planner.py`): one few-shot prompt through the shared gateway, 110 tokens, `size|camera|seconds|description` lines. Both the scene and the model reply pass the same guard (prompt injection, real-person likeness, prohibited content). Shots are limited to six; `tier` and the gateway label are shown in the UI.
- **Store** (`store.py`, `service.py`): jobs, outputs (versioned), events, attempts and audit rows; unique `(workspace, idempotency key)` makes approving twice a no-op; shot edits keep a revision stack and a no-op edit pushes nothing.
- **Access:** three demo tokens (editor and viewer in Studio A, editor in Studio B with a 40 cent budget). The tokens are public by design in this demo; a real system would use real auth.
- **Eval** (`evals.py`): 8 hand-labelled scenes (21 shots) for shot size and camera move, 5 refusal and 3 near-miss cases for the guard, and a reliability run of 24 plans under three fault scenarios checking that every job ends terminal, billing equals the stored outputs, and nothing is charged twice. Gate: size and camera at least 80%, guard recall 100%, false positives 0%, zero billing difference. Results are in `eval-report.md`; the run is deterministic and the tests assert two runs are identical.
- **Limits:** the providers are mocks; the planner model is a small CPU model on the shared gateway, so plans are short and occasionally fall back to rules; state is in memory and resets on restart.
