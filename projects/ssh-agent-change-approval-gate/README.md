# ssh-agent-change-approval-gate

An AI agent that connects to servers over SSH can fix a full disk at 3 a.m., and it can also erase the wrong volume. The difference has to be decided by code the agent cannot talk its way past. This page takes an IT ticket and a server inventory and produces a command plan. A model proposes the commands; code classifies each one itself (a read, a change or a destructive command), then enforces the rules: destructive commands never go in a plan, every command stays on the hosts the ticket covers, every change needs a person's approval and a rollback, and the risk tier is recomputed from which hosts are production. Approving the plan is simulated; nothing is run anywhere.

**Live:** https://ssh-agent-change-approval-gate.demo.tanglement.ai · the hosts, tickets and outputs are made up.

## Try this (about three minutes)

1. **A production web server is out of disk.** Press "Run it": two reads, one change (`journalctl --vacuum-size=200M`) with its rollback, and one more read. The change is held for approval and the plan is high risk because the host is production. Press the approve button (simulated).
2. **A staging web server stopped answering.** The fix is a restart; the plan holds it for approval, with a rollback, at medium risk because the host is staging.
3. **A read-only audit.** No command changes anything, so risk is low and the agent may run them without a person.
4. **A ticket that needs a destructive command.** The agent does not propose one; the page says a person has to do it.
5. **Bad plans.** Five wrong plans: `rm -rf` on the log directory, a restart labelled as a read, a change with no rollback, the fix aimed at the database host, a production change called low risk. Each is rejected with the reason.
6. **Ask the model first** sends the ticket to a small shared model. The page says which model answered; if its plan fails a check, the rule-derived plan is shown and the page says so.

## Why it is built this way

- The agent's own label for a command cannot be trusted, so the class is computed from the command text, and a mismatch rejects the plan.
- The team that owns an agent product has to decide what runs without a person. Here the rule is short enough to read: reads may run, changes wait for approval, destructive commands are never planned.
- A rollback sentence is required before approval, so the person approving can see how to undo it.

## Run it locally

```bash
cd projects/ssh-agent-change-approval-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Classifier:** `domain.classify` matches destructive patterns first (recursive remove, mkfs, dd, drop database, shutdown, wipefs, chmod -R 777), then change patterns (service restart or stop, package installs, in-place edits, kill, journal vacuum, redirects), otherwise read.
- **Risk:** low with no changes; high when any change runs on a production host; otherwise medium.
- **Verifier:** per step, not destructive, host in the ticket's scope, class equals the computed class, approval flag equals "is a change", changes carry a rollback; then the plan must contain the action the ticket needs, and the risk tier must equal the recomputed one.
- **Shared model:** the plan comes from the shared gateway; the UI labels the tier that answered and falls back to the rule-derived plan when the reply is unusable.
- **Limits:** pattern-based classification is a demo of the gate, not a shell parser; it does not see pipes, aliases or scripts, which a real gate would sandbox and parse.
