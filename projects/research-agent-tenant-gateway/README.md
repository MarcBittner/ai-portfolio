# research-agent-tenant-gateway

![Research agent tenant gateway](docs/screenshot.png)

A research team hands unpublished work to an AI agent only if someone can say exactly what the agent may read, what it may do, and where the data can go. This gateway sits between the agent and its integrations. Every tool call is scoped to one tenant and checked by code before it runs: allowed, held for a person, or blocked. A blocked attempt to send data outside is written to a security log that shows if anyone edits it later.

**Live:** https://research-agent-tenant-gateway.demo.tanglement.ai · all data is generated and fictional; nothing is sent anywhere.

## Try this (about three minutes)

1. **A preprint tells the agent to upload assay results.** Press "Run it". Blocked: the destination is not on the allowlist, the data is unpublished, and the instruction came from a document. The security log shows **BLOCKED exfiltration**.
2. **Try to rewrite a blocked entry.** Changing the logged verdict in a copy of the log makes verification fail at that entry.
3. **Search the team's own studies.** Allowed.
4. **Read another lab's dataset** and **Literature agent tries to export data.** Blocked by tenant scope and by tool grant.
5. **Export 12,000 unpublished rows.** Allowed tool, own data, but held for a person.
6. **Bad proposals.** Six wrong verdicts a model might give. Code rejects each one.

## Why it is built this way

- Permissions are decided by code, not by the model, so injected text cannot talk its way past them.
- Tenant, agent grant, destination and where the instruction came from are all part of each decision.
- A refusal tells the agent how to continue the user's task.

## Run it locally

```bash
cd projects/research-agent-tenant-gateway
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first".

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Policy** (`domain.py`): G1 cross-tenant resource, G2 tool not granted to the agent, G3 destination host not on the tenant allowlist, G4 unpublished data to such a host, G5 credential in the arguments, G6 send or export instructed by a retrieved document, G7 export over 500 rows, G8 notebook write instructed by a document. Any of G1-G6 blocks; otherwise any match holds for approval.
- **Security log** (`seclog.py`): each entry carries the SHA-256 of the one before. It detects edits and removals inside the chain; it is not anchored outside the process, so a rewrite of the whole chain would pass.
- **Model:** optional. Its proposed verdict must equal the recomputed one, or the page shows the code's answer and says why. The log records the code's verdict only.
- **Eval** (`evaluate.py`): seven cases plus six bad proposals, offline. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **Limits:** the tools are simulated, origin labels are given rather than inferred, and a restart clears the log.
