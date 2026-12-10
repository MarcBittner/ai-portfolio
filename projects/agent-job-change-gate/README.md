# Agent job change gate

Companies want AI agents to run their scheduled jobs: move a start time, add a retry, change what waits for what. Giving an agent the scheduler's admin API is the quick way and the dangerous one. One reasonable-looking change can make the month-end close late, or run a payment job twice.

This is a small working version of the layer in between. An agent can read the schedule and **propose** a change. Fixed rules apply it, hold it for the person who owns that work, or block it with the reason. Every step goes into a log that shows if anyone edits it later.

**Live:** https://agent-job-change-gate.demo.tanglement.ai (made-up jobs and people, no sign-in)

## Try this (about three minutes)

1. **Safe: add retries.** Press it, then **Propose change**. No rule objects, so it applies by itself.
2. **Breaks a deadline.** Moving one job to 04:30 looks harmless. Two steps downstream, the ledger consolidation now finishes 20 minutes late. Blocked, with the arithmetic shown.
3. **Could pay twice.** Retries on the payment run are blocked because that job is not safe to repeat.
4. **Needs a person.** Moving the payment run is held. Sign off as `finance-controller` and press **Approve**. Try `platform-lead` first: the wrong owner is refused.
5. **Roll back last change**, then **Edit an old entry, then verify** under the audit log.
6. **Show the tool list.** This is everything an agent can do. There is no approve tool.

## The design decisions

- **Propose, never mutate.** The agent-facing API has two tools: read the schedule, propose a change. Approval and rollback live on a different path that agents are refused on.
- **A closed list of operations.** Five typed operations, validated field by field. A new capability is added deliberately, with its rule and its test, not inherited from whatever the admin API happens to allow.
- **Rules in code, language in the model.** A model turns the sentence into operations. It cannot decide anything: a draft that touches a job the request did not name, or disagrees with its literal numbers, is thrown away and the page says so.
- **Judge the effect, not the request.** The gate recomputes every downstream finish time and compares it with deadlines before anything changes.
- **An approval is for one version.** If the schedule changed since the check, the approval is refused and the change must be proposed again.
- **Adoptable in an existing product.** The gate sits in front of the scheduler and uses only its job definitions, so it can be added without rewriting the scheduler: start read-only, then let low-risk operations through, then widen.

## Technical details

Python 3.11, FastAPI, one static page. State is in memory, one workspace per browser tab.

| Path | What it does |
|---|---|
| `GET /api/state` | schedule, version, audit log and chain check |
| `POST /api/ask` | plain sentence to operations to verdict |
| `POST /api/proposals` | typed operations to verdict |
| `POST /api/proposals/{id}/decision` | a person approves or rejects |
| `POST /api/rollback` | a person restores the previous version |
| `GET /api/eval` | 13 labelled changes and the verdict each gets |
| `POST /mcp` | MCP over HTTP: `list_jobs`, `propose_change` |

Code: `scheduler.py` (jobs and finish times), `operations.py` (the write surface), `policy.py` (the rules), `service.py` (approval, versions, rollback), `audit.py` (hash chain), `planner.py` (model draft and its checks).

```
pip install -e ".[dev]"
pytest -q
uvicorn jobgate.api:app --app-dir src --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable model drafting. Without it a rule parser handles the sample requests.

What is simulated: identity is picked from a list, not authenticated; nothing is actually scheduled; the hash chain shows edits but is not signed or stored outside the process.
