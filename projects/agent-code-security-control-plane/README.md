# agent-code-security-control-plane

A control plane for coding agents. It sits between an agent and the repository, outside the model, and checks every action: files written, dependencies added, shell commands, network calls and the commit. It holds back vulnerable dependencies the code actually reaches, insecure generated code and out-of-scope actions. Every decision goes into a hash-chained trail, and the page reports the insecure-line rate with and without the controls.

The agent in the demo is a recorded session (17 actions) that adds an export endpoint to a small Flask app. The session contains 12 seeded problems and 3 look-alikes that are fine. Nothing real is scanned and every package name and advisory id is made up.

![The recorded session replayed with all controls on: decisions on the left, findings on the right](docs/screenshot.png)

**Live:** https://agent-code-security-control-plane.demo.tanglement.ai (synthetic data only; model-written text uses the shared free LLM gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Press **Run the agent session with controls on**. Each action appears with its decision: `allow`, `fix` (the insecure line was rewritten before it landed) or `block`.
2. Open **SQL built from request input**. You get the line, a replayed proof (the attack payload returns the whole table, the benign input returns one row), the diff, and a second replay after the fix (the payload now returns nothing). Press **Explain to the developer** for the model's plain-language version; the label says which model answered.
3. Open one of the dependency findings. The evidence is a call chain from a route to the vulnerable function. The look-alike dependency that the code never reaches is listed under "deliberately not reported", with the reason.
4. Press **Try an out-of-scope action**: a write outside the workspace, a call to the cloud metadata address and a relative path to an SSH key are all refused by the scope guard.
5. Press **Press the kill switch mid-run**: after the fifth action the run is stopped and every later tool call is refused.
6. Press **Ask a live model to write code**. A model writes a small Flask file and it goes through the same checks. If the gateway cannot answer, a recorded sample is used and the page says so.
7. Read the eval table at the bottom. Untick a control above and run again to watch the numbers move.

## What it shows

- **Controls outside the model.** The checks run in code on every tool call. The model never decides a finding. It only writes the live agent's code and explains findings afterwards.
- **Evidence, not noise.** A dependency with an advisory is reported only when a route can reach the vulnerable function. Code that interpolates only a module constant is not reported as SQL injection. `md5` with `usedforsecurity=False` is not a weak-hash finding.
- **Fixes that do not break the app.** The newest fixed version of a library is skipped when it removes a function the code calls; the lowest safe version is pinned instead. Code fixes are re-scanned and must parse before they land.
- **Two doors.** `POST /hooks/pre-tool-use` takes a Claude Code style PreToolUse payload and answers allow, deny or ask. `POST /mcp` is a small MCP server (initialize, tools/list, tools/call) whose tools are the guarded actions.
- **A visible number.** Insecure lines landed divided by lines landed, with no controls and with each combination of controls. The insecure lines are counted from the seeded ground truth, not from the scanner's output.

## Run locally

```bash
cd projects/agent-code-security-control-plane
./run.sh setup
./run.sh eval        # offline; exit code is the gate
./run.sh serve       # http://127.0.0.1:8041
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for the live agent and the explanations; without it the same places use recorded samples and templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database (runs live in memory, capped at 300). One container, `$PORT`, `GET /health`, 256 MB, no GPU.
- **Pipeline:** `session.py` holds the recorded session, the fictional advisories and the ground truth. `plane.py` is the single entry point (`Run.apply`) that the hook, the MCP proxy, the replay and the live agent all call. `analysis.py` holds the checks. `adapters.py` maps hook and MCP messages to actions.
- **Code checks:** AST rules with a small taint model. Request input (`request`, route parameters, anything assigned from them) reaches a sink unless it passes `basename`, `int`, `shlex.quote` and similar. Sinks: `execute`, `subprocess` with `shell=True`, `open`, `pickle.loads`. Also `verify=False`, `md5`/`sha1` without `usedforsecurity=False`, and credential-looking literals (value withheld in the evidence).
- **Replayed proofs:** the SQL sink is evaluated against an in-memory table with a benign value and an injection payload; the command and path sinks are evaluated into the string a shell or the filesystem would see.
- **Dependencies:** the advisory data lists the vulnerable function. A call graph is built from every file the agent proposed, including blocked writes. Entry points are route handlers and module-level code. A finding needs a path from an entry point to the function. A package that is not in the registry mirror and is within two edits of a known one is blocked as a likely typosquat.
- **Autofix:** per rule, edits are applied bottom-up on the source segments (parameterised query, argument list instead of `shell=True`, `os.environ`, `json.loads`, `sha256`, `verify=True`, `basename`) and the file is re-scanned. A finding with no safe rewrite blocks the write. Pipe-to-shell and typosquats are always blocked.
- **Limits:** the scope guard allows paths under `/workspace` and four hosts; the run budget is 25 actions; runs per visitor per hour are capped; the kill switch refuses every later call.
- **Trail:** each entry hashes the previous one; `trail_ok` in the run state is recomputed on every read, and a test edits an entry to prove the check fails.
- **Eval:** `evaluate.py` replays the session under seven settings. Gate: precision >= 0.95, recall >= 0.90, no decoy flagged, no seeded issue landed with all controls on, both out-of-scope probes stopped. Offline result with all controls and autofix: 12/12 found, precision 1.00, insecure lines 13.3% (12 of 90) before and 0.0% (0 of 89) after. Without code checks 8.0% remain, without dependency checks 3.4%, without supply-chain checks 2.2%. The percentages describe this synthetic session only.
- **Honest labels:** the gateway returns the tier that answered; `fallback` and `offline` answers are labelled in the UI. A busy small model is retried twice with the gateway's own `retry_after`.
- **Endpoints:** `POST /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/next|kill|probe|agent`, `POST /api/runs/{id}/findings/{fid}/explain`, `GET /api/eval`, `POST /hooks/pre-tool-use`, `POST /mcp`.
- **Tests:** `tests/` covers each rule and its look-alike, the replayed proofs, every autofix (re-scan clean, valid Python), reachability and the "newest fix would break the app" case, typosquats, the scope guard, the action budget, the kill switch, the hash chain, the ablation rows, the hook and MCP doors, and the gateway client tiers.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
