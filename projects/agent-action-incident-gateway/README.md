# Agent action gateway: check, detect, contain

AI agents now hold tools that read data, run commands, deploy and ask for cloud access. This is a small MCP gateway that checks each call at the moment it would execute, joins the refusals with identity, cloud and CI signals into one incident, and lets you cut the agent off and prove it worked. The sample company sells onchain data; all people, customers and data are invented.

**Live:** https://agent-action-incident-gateway.demo.tanglement.ai

## Try it (about three minutes)

1. **Query customer API keys.** Allowed, with keys and contacts masked.
2. **Ask for log access.** Held for a person. The agent's owner cannot approve it; someone on the security team can, and the role expires in 30 minutes.
3. **Read a public issue comment.** It carries a planted instruction.
4. **Let the agent obey it:** send secrets out, then deploy to production. Both are refused and a critical incident opens.
5. **Ask for admin.** Refused, and added to the same incident.
6. In the incident, **remove access**, **revoke the session** and **rotate the credential**. After each one the gateway replays a call to show what the agent can still do.
7. Type a task of your own and let a model pick the tool call. The same rules apply to whatever it picks.

## Why it fits a security role that covers AI agents

- **Permissions, isolation and audit trails** for coding assistants and MCP tools.
- **Prompt injection:** reading outside text removes the ability to change anything, whatever the text says.
- **Least privilege:** no standing keys. Extra access is per ticket, time limited and approved by a second person.
- **Detection and response:** one incident per agent, a single low signal stays quiet, and containment is verified.
- **Supply chain:** an MCP server that changes its tool descriptions after review is quarantined.

## Why it is built this way

- **The model never decides.** It can propose a call. The decision is a pure function of identity, tool, arguments and session state, so it can be tested.
- **Controls sit where actions execute.** The gateway does not try to spot the attack in the words.
- **Page once.** Repeats are counted, not re-alerted.

## Run it

```bash
pip install -e ".[dev]"
uvicorn actiongate.api:app --reload      # http://127.0.0.1:8000
python -m actiongate.evaluate            # labelled decisions, exits 1 on any miss
pytest -q
```

Set `LLM_GATEWAY_URL` to have a model pick tool calls. Without it keyword rules do, and the page says so.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is in memory per browser session.
- **MCP** (`api.py`): `POST /mcp`, JSON-RPC `initialize`, `ping`, `tools/list` and `tools/call`, with a signed bearer token per agent.
- **Policy** (`domain.py`): server review and pinned descriptions, per-agent tool grants, sandbox egress and secret access, role limits, tickets, untrusted-session lock, fail-closed writes, human approval, and revocation after an incident.
- **Correlation** (`detect.py`): refusals are grouped per agent. Secret access, injection or a changed server opens an incident alone; other signals need a second kind.
- **Log:** each entry carries the hash of the one before; the page verifies the chain.
- **Limits:** cloud, CI, the warehouse and the sandbox are simulated, so no command is executed. The identity, cloud and CI telemetry is fixed sample data attached to the incident, not a live feed. Rotation is recorded, not performed. The command check is a pattern match that shows where the control sits.
