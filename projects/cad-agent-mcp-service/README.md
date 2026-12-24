# cad-agent-mcp-service

![cad-agent-mcp-service](docs/screenshot.png)

An MCP server that lets AI agents create and check CAD parts, with a job queue that runs untrusted scripts under hard limits and writes a tamper-evident audit record for every call.

**Live:** https://cad-agent-mcp-service.demo.tanglement.ai (synthetic parts, no real data)

## What it shows

Agents that touch design and manufacturing systems need three things before anyone lets them near production: a narrow set of tools they are allowed to call, a place to run their code where a bad script cannot hurt anything, and a record of exactly what happened. This demo builds all three around a small parametric part kernel (boxes, cylinders, holes, mass, machining quote, manufacturability checks).

## Try it (about 3 minutes)

1. **Job tab.** A benign script is preloaded. Press *Submit job*. The run record lists what ran, what it touched, what was denied.
2. Click the hostile samples (network connection, reading the planted service key, detecting the sandbox, CPU burn, 80 GB allocation) and submit each. Each one is stopped and the record says by which control.
3. Switch *Run as* to the viewer identity and submit the benign job: refused before it is queued, because that identity has no `script:run` scope.
4. **Red team tab.** Run the suite: 15 attacks, each attempted and blocked, with the control that stopped it and its audit record.
5. **Design agent tab.** Pick a sample brief. The agent builds the part through the MCP tools, repairs a thin wall or an over-budget mass, and says "infeasible" when the request cannot be met. The brief with an embedded attack shows the agent never runs text it was given as code.
6. **Onboarding tab.** Register a new agent, handshake over MCP, first scored run: one click, timed on the server. Choose the read-only identity to see the permission check refuse it.
7. **Eval tab** and **Audit tab** show the per-class scores and the hash chain.

The free-form sample and the "Shared LLM gateway" setting use a real model through the shared gateway (it phrases the summary, and reads briefs the rules cannot parse). When the small fallback model answers, the page says so; when the shared gateway is busy the page says that instead and the deterministic text is shown. On the CPU tier this can take up to a minute.

## Why it is built this way

- **Code decides, the model narrates.** Dimensions, repairs, mass budgets and verdicts come from tested code. The model reads free-form briefs (its numbers must appear in the brief) and phrases the summary (every number it states must come from the tool results, otherwise its text is dropped).
- **Same surface for everyone.** The design agent calls the same MCP endpoint an outside agent would, so scopes and audit apply to it too.
- **Defence in depth, stated honestly.** Scripts run in a separate process with an empty environment and kernel limits, behind an AST check, restricted builtins and a Python audit hook. Those Python layers explain a denial but can be got around, so the kernel itself refuses files, network, new programs and other processes before the first line of a script runs. This is not a substitute for VM isolation; the container adds a read-only filesystem and dropped capabilities.

## Run locally

```bash
cd projects/cad-agent-mcp-service
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn cad_agent.api:app --port 8080
```

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (audit log), static single-page UI. One container, 512 MB, no external services.
- **MCP:** `POST /mcp`, JSON-RPC 2.0, methods `initialize`, `ping`, `tools/list`, `tools/call`; bearer tokens carry scopes (`cad:read`, `cad:write`, `cad:export`, `script:run`). Tool arguments are validated against strict JSON schemas (`additionalProperties: false`). Demo tokens: `demo-viewer`, `demo-designer`, `demo-agent`.
- **Tools:** `create_part`, `add_hole`, `get_properties`, `check_dfm`, `quote`, `render_svg`, `list_parts`, `run_cad_script`.
- **Queue:** `POST /api/jobs`, `GET /api/jobs/{id}`; 2 workers, a pending quota per identity and at most 8 waiting jobs in all; request size (256 KB), scope, schema and quota are checked before a job is accepted. The last 60 jobs are kept.
- **Sandbox:** child process, empty environment, limits CPU 2 s, address space 160 MB, wall clock 4 s, 64 KB of output, 1 MB file size, 32 descriptors, no core dump. Before a script runs, the process gives up every system call except writing its answer, managing its own memory and ending (a seccomp allow-list that cannot be undone), so the kernel refuses opening any file, any connection, any new program or process and any signal. Running submitted scripts needs Linux on x86-64 or arm64; where the lock cannot be set, nothing runs. Python layers above it: size cap, AST allowlist (imports limited to `math` and `json`, no dunder attributes, no `open`/`eval`), restricted builtins, then a CPython audit hook that names and records each denied socket, process or file event. The red-team suite runs its escapes again with the AST layer switched off to show the audit hook stopping those attacks. `tests/escape_check.py` first gets past all Python layers and then checks that the kernel refuses; it also runs as one plain file.
- **Answers:** the server reads at most 64 KB from a script, checks every field, and works out a part's mass and manufacturability findings again itself. Two scripts run at a time; an MCP script call or a red-team run that finds no free slot is told so at once.
- **Audit:** SQLite table; each row stores `sha256(prev_hash, seq, ts, actor, action, outcome, detail)`. Triggers reject UPDATE and DELETE; `GET /api/audit` verifies the chain and reports the first bad record. The newest 2,000 records are kept; the hash of the last dropped one is stored, and the check starts there. The log is in memory and resets when the container restarts.
- **Part kernel:** analytic volume and mass, outline and overlap checks for holes, DFM rules (minimum drill 2 mm, minimum wall and web 1.5 mm, depth-to-diameter 4, minimum thickness 1 mm), machining-time quote.
- **Agent:** rule parser for briefs, grounded model extraction for free-form ones, repair loop (move holes inward, thin the part, switch to a lighter unpinned material), up to 8 repairs, otherwise `infeasible` with the reason.
- **Eval:** 8 briefs in four classes (nominal, repair, infeasible, injection); gate fails on any miss. `POST /api/eval`, also covered by `pytest`.
- **LLM:** `LLM_GATEWAY_URL` (set to the shared gateway on the demo host). The response tier and label are shown whenever a fallback model answered. Without it the offline path is complete.
- **Known limits:** the AST layer and the audit hook can be got around from inside Python, which is why the kernel lock and the container exist. A script that does so can still report a false `result`, status or list of denials for its own run. The part kernel is a teaching-size model, not a CAD engine.
- **Deploy:** `Dockerfile` (non-root, `$PORT`, `GET /health`), `oracle.conf` (512 MB, 1 CPU).
