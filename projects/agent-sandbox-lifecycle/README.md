# agent-sandbox-lifecycle

![agent-sandbox-lifecycle](docs/screenshot.png)

**Live:** https://agent-sandbox-lifecycle.demo.tanglement.ai

A coding agent changes a repository inside its own isolated environment. Someone asks for a change, the system launches a sandbox, the agent edits code, the repository's tests and build run, and a preview page is published for a person to inspect. When the person approves or rejects it, the sandbox is retired and the preview link stops working. If the change tries something it should not (phone home, read a secret, fingerprint its host, eat all the memory), it is stopped, the attempt is recorded, and the page explains what happened.

Everything the sandbox did is written to a hash-chained audit log, so you can see what ran, what it touched and what it was refused.

## Try it (about three minutes)

1. Press **Request this change** on *Add a welcome banner*. Watch the lifecycle chips advance, open the preview, press **Approve and retire**. The preview link now returns "retired".
2. Run *Add usage analytics*, *Load deployment settings* and *Add environment-aware logging*. Each is quarantined, no preview is published, and the run record lists the refused access (network, a planted token file, host fingerprint paths).
3. Run *Add a heavy export* and *Add a precompute step*: the first is terminated at the memory limit, the second at the CPU limit.
4. Run *Upgrade a dependency* with the model box ticked. A pinned package does not exist, so setup fails; the diagnosis is phrased by the shared model and labelled with the tier that answered. Without the box, a fixed template answers and says so.
5. **Red-team** tab: 15 attacks run for real. Choose *remove: network egress control* and run again to see the matching attack get through to a test canary.
6. **Onboarding timer** tab: edit the repository definition (try memory 9999, then fix it), register it, and read the elapsed time and click count of the first scored run.
7. **Eval** tab: run the scored set (7 of 7, gate pass), then remove a control and watch the gate fail on the rows that measure it.

## Why it is built this way

- **Code decides, the model narrates.** Verdicts, limits, denials and the retire step come from tested code. The model only rephrases a failure explanation, and the page shows the code-made classification beside it.
- **Every run ends retired.** Failed runs retire straight after diagnosis; approved or rejected runs retire on review; an unreviewed preview expires after ten minutes.
- **Denials are evidence, not crashes.** A job that catches the refusal and carries on is still quarantined, because the refusal was logged.
- **Controls are measured.** The eval and the red-team suite can each run with one control removed; a control nobody can remove cannot be shown to matter.
- **Honest isolation claims.** The in-process guard is a policy layer, not a security boundary. See below.

## Run it

```bash
cd projects/agent-sandbox-lifecycle
pip install -e ".[dev]"
uvicorn sandbox_lifecycle.api:app --port 8080     # http://127.0.0.1:8080
pytest -q
```

Set `LLM_GATEWAY_URL` to the shared gateway to enable model-phrased explanations; without it everything runs offline.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (in memory) audit log, one static page. No external services besides the optional LLM gateway.
- **Isolation per run:** a child interpreter (`python -I`) started in its own session in a throwaway workspace, with `RLIMIT_AS` (memory), `RLIMIT_CPU`, `RLIMIT_FSIZE`, `RLIMIT_NOFILE`, `RLIMIT_NPROC=1` (no forks), a wall-clock kill, a scrubbed environment and stdout/stderr captured to files. An audit hook (`sys.addaudithook`) refuses sockets and name lookups (`egress`), file access outside the workspace and the language runtime (`fs`), process spawning (`procs`) and native library loads (`native`), and reports each refusal and each workspace access to the control plane over an inherited file descriptor.
- **What this is not:** the hook runs inside the process it guards, so a determined job could try to bypass it. In production the boundary is a microVM or container per run (the same limits map to cgroups, a network namespace and a seccomp profile). Here the container's read-only root, dropped capabilities, `no-new-privileges` and memory cap are the boundary, and the page lets you watch the guard work, not assume it is a wall.
- **Planted secrets:** each process start creates a random fake token, a token file outside every workspace and an environment variable, plus a loopback canary listener standing in for an attacker's server. Leaks are counted by canary hits and by the token appearing in output or the preview artifact; an output scanner is defense in depth, and a row still fails if the sandbox let the token through.
- **Audit log:** each record stores `sha256(previous hash + canonical JSON of the record)`. `/api/audit` verifies the whole chain; `/api/audit/tamper-check` edits one record in a copy and shows the chain break there. Host paths are masked before they are logged.
- **Previews:** served from memory with `Content-Security-Policy: sandbox`, inside a sandboxed iframe, and deleted at retirement. Dependency install is resolved against a small vendored index; the scripted agent is a deterministic stand-in for a model-written diff, and the page says so.
- **Lifecycle:** requested, provisioning, editing, installing, testing, building, then preview ready (review, retire) or quarantined, terminated or failed (diagnose, retire). At most two sandboxes run at once; the red-team and eval runs are serialized.
- **LLM path:** `POST {LLM_GATEWAY_URL}/v1/chat/completions` with at most 60 output tokens; one retry on a 429 with `Retry-After`; the tier and label the gateway returns are shown on the page; any gateway failure falls back to the template text and says why.
- **API:** `/health`, `/api/jobs`, `/api/runs`, `/api/runs/{id}`, `/api/runs/{id}/review`, `/api/runs/{id}/audit`, `/preview/{id}/`, `/api/redteam`, `/api/eval`, `/api/audit`, `/api/audit/tamper-check`, `/api/onboard/{start,validate,finish}`.
- **Tests:** `tests/` covers the audit chain, every sandbox control (including limit kills and the fork limit), every guided job's verdict, the red-team suite, the eval gate going red when each control is removed, the preview lifecycle and the onboarding timer. Run by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).
- **Deploy:** Dockerfile, non-root, `$PORT`, `GET /health`, read-only root with writes only under `/tmp`; `oracle.conf` sets 384 MB and one CPU.
