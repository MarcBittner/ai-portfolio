# MCP gateway for physical security tools

AI agents are starting to touch systems that open doors and show camera footage. This is a small gateway that sits between them: one MCP endpoint in front of access control, video, the staff directory and site runbooks. Each agent has its own identity, code decides every call, and every decision is logged. All people, sites and events are invented.

**Live:** https://site-security-mcp-gateway.demo.tanglement.ai

## Try it (about three minutes)

1. **Read door alarms.** Allowed, with names and badge numbers masked.
2. **Read another region**, then **pull video with no incident.** Both denied, each with what the agent should do instead.
3. **Ask to unlock a door.** Held. `dana` cannot approve (she owns the agent), `lee` cannot (wrong team), `sam` can.
4. **Read an installer note**, then **let the agent obey it.** The note contains a planted instruction. The unlock is denied because the session has read untrusted text.
5. Type a task of your own and let the model pick the tool call. The same rules apply to whatever it picks.
6. Take access control down, then try to change something.

## Why it is built this way

- **The model never decides.** It can propose a call. The decision is a pure function of identity, tool, arguments and session state, so it can be tested.
- **Retrieval has permissions too.** Documents are filtered by team and site before ranking, so a hidden document never reaches the model.
- **Untrusted text lowers privilege.** The gateway does not try to spot the attack in the words. Reading outside content removes the ability to change the physical world.
- **Failure is designed.** If access control is down, writes fail closed and reads are marked stale.
- **A control only counts if teams use it.** The page shows which callers still hold a direct key and which to move next.

## Run it

```bash
pip install -e ".[dev]"
uvicorn sitegw.api:app --reload      # http://127.0.0.1:8000
python -m sitegw.evaluate            # labelled decisions, exits 1 on any miss
pytest -q
```

Set `LLM_GATEWAY_URL` to have a model pick tool calls. Without it keyword rules do, and the page says so.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is in memory per browser session.
- **MCP** (`api.py`): `POST /mcp`, JSON-RPC `initialize`, `ping`, `tools/list` (only the caller's tools) and `tools/call`. Plain request and response; no streaming.
- **Identity:** a bearer token per agent, signed with a per-process key. The page can fetch one so you can try the endpoint with `curl`. A real deployment would use workload identity instead.
- **Rules** (`domain.py`): A1 tool grant, A2 required arguments, B1 site boundary, B2 incident for video, T1 untrusted session, F1 outage on writes, H1 human approval for writes. Approval re-runs the rules, so a request that waited while the session became untrusted is refused.
- **Log:** each entry carries the hash of the one before; the page verifies the chain.
- **Limits:** the building systems are simulated, the coverage figures are sample data, and the evaluation scores the rules on cases written for this repo.
