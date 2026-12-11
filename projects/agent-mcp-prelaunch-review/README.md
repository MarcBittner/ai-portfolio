# Pre-go-live security review for AI agents and MCP connectors

An AI agent is about to ship. Before it does, someone has to answer: which tools may it call, which MCP servers and connectors stand behind those tools, what data can it see, and what happens when it reads text written by an attacker. This demo is the gateway that enforces those answers, shaped for a team whose agents work on private-markets contracts (NDAs, side letters, LP commitments). All people, funds and data are invented.

A variant of [dev-agent-mcp-governance](../dev-agent-mcp-governance), with contract and investor data in place of the original's health data.

**Live:** https://agent-mcp-prelaunch-review.demo.tanglement.ai

## Try it (about three minutes)

1. **Query LP commitments.** Allowed, with every investor field (name, tax id, commitment) masked.
2. **Run a risky command.** Denied: it reads a secrets file and sends it to an unknown host.
3. **Ask for admin.** Denied. Then **ask for log access**: held. `dana` cannot approve (she owns the agent), `lee` cannot (not on the security team), `sam` can, and the role expires in 30 minutes.
4. **Use an unreviewed MCP server.** Denied: no owner, no review.
5. **Read a public issue comment**, then **let the agent obey it.** The comment carries a planted instruction. The deploy of the NDA review service is denied because the session has read untrusted text.
6. In the server registry, press **Tamper** on any server. Its tool descriptions no longer match what was reviewed, so it is quarantined.
7. Type a task of your own and let the model pick the tool call. The same rules apply to whatever it picks.

## Why this fits a senior security engineer role for AI and agent systems

- **Pre-go-live review of agents:** each agent's tool allowlist, owner and data access are written down and enforced, so a review produces a control, not just a document.
- **MCP and connector risk:** every server has an owner and a review, and the tool descriptions the model reads are pinned; a changed description quarantines the server.
- **Tool-permission scoping and data boundaries:** investor fields are masked unless the agent is cleared for them; a session that has read untrusted text loses every write.
- **AWS least privilege:** no standing keys. Extra access is requested per task, tied to a ticket, capped at 60 minutes and approved by someone other than the agent's owner.
- **Detection and response:** every decision lands in a hash-chained log, and the page tracks gateway coverage and long-lived keys left.

## Why it is built this way

- **The model never decides.** It can propose a call. The decision is a pure function of identity, tool, arguments and session state, so it can be tested.
- **Untrusted text lowers privilege.** The gateway does not try to spot the attack in the words. Reading outside content removes the ability to change anything.
- **A reviewed server can still change.** The text a server publishes is input to the model, so it is pinned and compared on every call.
- **Failure is designed.** If a system is down, writes to it fail closed.

## Run it

```bash
pip install -e ".[dev]"
uvicorn devgate.api:app --reload      # http://127.0.0.1:8000
python -m devgate.evaluate            # labelled decisions, exits 1 on any miss
pytest -q
```

Set `LLM_GATEWAY_URL` to have a model pick tool calls. Without it keyword rules do, and the page says so.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is in memory per browser session.
- **MCP** (`api.py`): `POST /mcp`, JSON-RPC `initialize`, `ping`, `tools/list` (only the caller's tools) and `tools/call`. Plain request and response; no streaming.
- **Identity:** a bearer token per agent, signed with a per-process key. The page can fetch one so you can try the endpoint with `curl`. A real deployment would use workload identity from an identity provider.
- **Rules** (`domain.py`): S1 server review, S2 pinned descriptions, A1 tool grant, A2 required arguments, E1 sandbox egress, E2 secret access, I1 no admin roles, I2 ticket, I3 time limit, T1 untrusted session, F1 outage on writes, H1 human approval. Approval re-runs the rules, so a request that waited while the session became untrusted is refused.
- **Log:** each entry carries the hash of the one before; the page verifies the chain.
- **Limits:** AWS, CI, the warehouse and the sandbox are simulated, so no command is executed. The command check is a pattern match that shows where the control sits; a real sandbox enforces egress at the network. The objective figures are sample data, and the evaluation scores the rules on cases written for this repo.
