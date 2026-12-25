# A gateway between AI agents and building security systems

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-security-mcp-gateway.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![MCP](https://img.shields.io/badge/MCP-server-444444)

Security teams want AI agents to help with door alarms and footage, but those systems open
real doors. Here code decides what each agent may do, a person approves changes, and
decisions are logged.

**Live demo: [site-security-mcp-gateway.demo.tanglement.ai](https://site-security-mcp-gateway.demo.tanglement.ai)**

All people, sites, badges and events are invented, and the building systems are simulated.

![The gateway page with an agent's call, the decision and the rule behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-security-mcp-gateway/docs/main.webp)

## Try it

1. Under **1 · Try these in order**, press **a. Read door alarms**. The answer is ALLOW, with names redacted.
2. Press **b. Read another region**, then **c. Pull video with no incident**. Both are DENY, with the rule and what to do instead.
3. Press button **d.**, which asks to open the server room door. It is HOLD. Press **dana**, then **lee**, then **sam**. Only the third is accepted.
4. Press **e. Read an installer note**, which carries a planted instruction, then **f. Agent obeys the note**. It is DENY, rule T1.
5. Type a task in the text box and press **Let the model pick the tool call**. The same rules judge the result.

## What it does

| Part of the page | What it does |
|---|---|
| Try these in order | Six prepared calls and a **Start over** button |
| Or give an agent a task in your own words | Choose an agent, type a task, and see the call the gateway judged and the decision |
| Break a dependency | Takes the access control or video system down, then restores it |
| Decision log | Agent, tool, decision, rules and approver for recent calls in your session, and a hash chain check |
| Adoption | Sample figures for which callers still hold a direct key and which to move next |
| Policy evaluation | Runs 18 labelled cases through the rules |
| Call it as an MCP server | A `curl` command with a token for one agent |

## Why it is built this way

- **The model proposes, code decides.** A model returns a tool name and arguments, then `decide` judges the call. The limit: it can still pick the wrong call among those the agent may make.
- **Runbooks are filtered before ranking.** Search keeps documents for the named site that the agent's team may read, then returns up to two. The limit: access is by team and site, not by person.
- **The agent's owner cannot approve its change.** Door requests also need someone from security operations. The limit: the approver is a name sent with the request, with no login.
- **Changes stop when the system behind them is down.** A change the agent may otherwise ask for is denied with rule F1. The limit: the outage is a switch on the page, not a health check.

![The agent's door request refused after it read the installer note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-security-mcp-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[MCP client] -->|POST /mcp with agent token| A[FastAPI app]
  B[Browser page] -->|JSON| A
  A -->|task text| L[llm.py]
  L -.->|optional| M[Chat completions endpoint]
  L -.->|fallback| K[Keyword rules]
  A --> S[Session]
  S --> D[decide in domain.py]
  S --> T[Simulated tools]
  S --> G[(Hash-chained log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Agent protocol | MCP requests at `/mcp` |
| Model | Optional chat completions endpoint, else keyword rules |
| Data | Invented, in Python; state in memory |
| Tests | pytest and a labelled evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/site-security-mcp-gateway
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m sitegw.evaluate          # labelled decisions, exits 1 on a miss
pytest -q
uvicorn sitegw.api:app --reload    # http://127.0.0.1:8000
```

With `LLM_GATEWAY_URL` set, tasks go to `/v1/chat/completions` there, with no API key or model name. If the call cannot connect or times out, or the reply text holds no JSON, keyword rules pick. A wrong address or an oddly shaped reply can fail the request.

## Technical details

- **Identity:** `/mcp` needs a token signed for that agent. The page's own routes take an agent name with no token, and a public route hands out a token for any agent. This is a demo.
- **Approval:** a badge access grant can be approved by anyone on the list of four except the agent's owner.
- **Log:** each entry stores a hash of itself and the one before. A session's log holds up to 100 entries, in memory. **Start over** and the session cap drop it. An approver who is turned away is not logged.
- **Privacy:** names and badge numbers are masked for agents that do not need them.
- **Not included:** a database, user accounts, real building systems or rate limits.
