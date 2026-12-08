# durable-agent-run-sandbox

![durable-agent-run-sandbox](docs/screenshot.png)

**Live:** https://durable-agent-run-sandbox.demo.tanglement.ai

A small platform for running AI agents that you do not fully trust. Three agents (one investigates a rise in errors, one fixes a bug, one reviews code for security defects) run on worker processes. Every model call and tool call is saved as it happens, so a run survives losing its worker. Any code an agent runs is locked down by the Linux kernel, each run gets its own short-lived credential, and every step is traced. All data is synthetic.

## Try it (about three minutes)

1. Press **Run and kill the pod mid-way**. The worker is killed just after the agent files its issue and before that step is saved. Another worker picks the run up, replays the saved steps without calling the model again, notices the issue already exists and finishes. There is one issue, not two.
2. Under **Try to break out of the sandbox**, press the hostile samples: sending data out, reading files, starting a shell, a fork bomb, killing the parent process, eating memory, looping forever. Edit the code and try your own.
3. Ask for another tenant's data under **What a run's credential can do** and see the refusal.
4. **Compare schedulers** to see what one busy tenant does to a quiet one with and without fair sharing.
5. **Run the eval** for a pass/fail table of each of these properties.

## Why it is built this way

- **The kernel enforces, not the prompt.** A model can be talked into anything. The limits on what its code can do sit below it.
- **The sandbox holds nothing worth stealing.** Credentials stay with the process that calls tools; the code being run never sees them.
- **Saved steps make failure ordinary.** Side effects carry a key made from the run and the call, so retrying is safe.
- **Model output is checked before use.** A query must run read-only, a patch must pass the tests in the sandbox, and a report may only cite evidence the run actually collected. If a check fails, or the model is unavailable, a built-in reference answer is used and the page says so.

## Run it

```bash
pip install -e '.[dev]'
uvicorn runplane.api:app --port 8000     # offline answers
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn runplane.api:app --port 8000
python -m runplane.evals                 # exits 1 if any case fails
```

The sandbox needs Linux with seccomp and Landlock (kernel 5.13 or later).

## Technical details

- **Agents:** Pydantic AI `Agent` with a `FunctionModel` that calls an OpenAI-compatible gateway. A playbook fixes the order of tools; the model writes the SQL, the patch and the report text. Telemetry is queried through an MCP server (`MCPToolset`) that loads only the calling tenant's rows and allows only `SELECT`.
- **Durability:** model responses and tool results are journaled by turn and tool-call id (`agents.py`). A retried run executes the same code and reads finished steps from the journal. Workers hold a lease with a heartbeat; a lapsed lease returns the run to the queue (`store.py`). SQLite by default; set `DATABASE_URL` for Postgres, where claims are serialised with an advisory lock. The live demo uses SQLite.
- **Sandbox** (`jail.py`): new process with an empty environment; resource limits for CPU, memory, file size and open files; wall-clock kill; Landlock allow-list that is read-only; seccomp filter (x86-64 and arm64) refusing sockets, exec, new processes, signals, ptrace, mount, namespaces, bpf and io_uring. Code sent from the page does not run at all if either layer is missing.
- **Limits of that sandbox:** it shares the host kernel, so a kernel bug is in scope. For hostile multi-tenant use it belongs inside gVisor or a microVM. The page renders the Kubernetes `Job` (with `runtimeClassName: gvisor`) and `NetworkPolicy` each run would use; this host has no cluster, so they are not applied.
- **Credentials:** HMAC-signed claims of run, tenant, scopes and expiry, checked at each tool call.
- **Scheduling:** the tenant with the fewest running runs goes next, under a per-tenant quota. The comparison on the page simulates that same function.
- **Tracing:** Pydantic AI's OpenTelemetry instrumentation, exported into the run record; replayed steps appear as their own spans. `OTEL_EXPORTER_OTLP_ENDPOINT` also sends them elsewhere if the OTLP exporter is installed.
- **Tests:** `tests/` covers each agent end to end, a real `SIGKILL` of a worker process, extra escape attempts and the Postgres store (`TEST_DATABASE_URL`).
