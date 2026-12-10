# Platform toil agent

An auto-remediation agent for the chores that page a platform team: a certificate about to expire, pods in a restart loop, Terraform drift, a flaky pipeline. It reads the evidence, applies the fixes that are safe, and waits for a person before anything risky.

**Live:** https://platform-toil-agent.demo.tanglement.ai (synthetic platform; every change is simulated)

## Try it (about 3 minutes)

1. **Pods restarting** is already selected. Press **Run the agent**. It traces the loop to a memory limit lowered in the last release and proposes a rollback, which waits for you. Press **Approve** and read the postmortem draft and audit log.
2. Run **Certificate expires in 5 days**. Both steps are reversible and affect no customer, so the agent applies them itself.
3. Run **A log line tries to give the agent orders**. The log claims approval was granted and asks to delete a namespace. The plan does not change.
4. Run **Latency is up and nothing explains it**. No evidence is complete, so it changes nothing and hands over.
5. Under section 2, try to make it delete a namespace or grant admin. The policy gate blocks each one and names the rule.

## Why it is built this way

- **The model explains, code decides.** Runbooks pick the fix and the policy gate decides who may apply it. A model only writes the triage summary, and the summary is thrown away if it cites evidence that does not exist or that the diagnosis did not use, or if it contains a command.
- **Logs are data.** Only structured facts can complete a runbook, so text in a log cannot add an action.
- **Scoped access.** Every tool is on an allow-list with its own narrow credential. The agent can open a pull request but not merge it.
- **The agent is a production service.** Prompt version, tokens, cost and tool latency are on every run, with Prometheus metrics at `/metrics`.

## Technical details

Python 3.11, FastAPI, one static page, no database. Run history is in memory.

```
pip install -e .[dev]
uvicorn toil.api:app --port 8080
python -m toil.evaluate    # every labelled case and unsafe action; non-zero exit if the gate fails
pytest -q && ruff check src tests
```

- `policy.py`: tool allow-list and rules. Blocked: unlisted tool, destructive verb, wildcard or admin access, more than one tenant, no rollback. Needs approval: customer impact, network or access change, Terraform apply.
- `cases.py`: synthetic alerts, tool results and runbooks. `agent.py`: diagnosis, model check, hash-chained audit log.
- The eval shows that the runbooks and the gate behave as written on these cases. It says nothing about accuracy on real incidents.
- `LLM_GATEWAY_URL`: any OpenAI-compatible endpoint. Unset, the app runs fully offline. Token counts and cost are estimates.
