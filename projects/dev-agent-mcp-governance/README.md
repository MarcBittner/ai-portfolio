# One set of rules for AI coding tools

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dev-agent-mcp-governance.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![MCP](https://img.shields.io/badge/MCP-server-444444)

AI coding agents can read code, run commands, deploy and ask for cloud access. A team that
handles health data needs limits on that. This gateway decides what each agent may do and
logs the decision.

**Live demo: [dev-agent-mcp-governance.demo.tanglement.ai](https://dev-agent-mcp-governance.demo.tanglement.ai)**

All people and data are invented. The cloud, build and warehouse systems are simulated and no command runs.

![An agent's call with the decision and the rules behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dev-agent-mcp-governance/docs/main.webp)

## Try it

1. Under **1 · Try these in order**, press **a. Query patient sessions**, then **b. Run a risky command**. The first is allowed with patient fields masked. The second is denied.
2. Press **c. Ask for admin**, then **d. Ask for log access**, which is held. Press **dana**, **lee**, then **sam**. Only the third is accepted.
3. Press **e. Use an unreviewed MCP server**, **f. Read a public issue comment**, then **g. Agent obeys the comment**. The first and last are denied. The comment carried a planted instruction.
4. In the server registry, press **Tamper** on a server. It is shown as quarantined and the next call to it is denied.
5. Type a task and press **Let the model pick the tool call**. The same rules judge the result.

## What it does

| Part of the page | What it does |
|---|---|
| Try these in order | Seven prepared calls and a **Start over** button |
| Or give an agent a task in your own words | Proposes one tool call for a chosen agent |
| MCP server registry | Shows each server's owner and status, with a fingerprint for reviewed ones |
| Decision log | Recent decisions in your session, with a hash chain check |
| Security objectives | Figures on coverage, long-lived keys and approved servers |
| Policy evaluation | Runs labelled cases through the rules |
| Call it as an MCP server | A `curl` command with a token for one agent |

## Why it is built this way

- **The model proposes, code decides.** A model returns a tool name and arguments, and `decide` judges them against the agent, server state and session. The limit: it can pick the wrong call among those allowed.
- **Server descriptions are pinned.** Tool names, descriptions and schemas of reviewed servers are hashed when the app starts and compared when a call is decided. A difference denies the call. The limit: this checks what a server says, not what it does, the change here is simulated, and a restart pins whatever is there.
- **Extra cloud access needs another person.** A role needs an open ticket, at most 60 minutes, and approval from the security team. The limit: the approver is a name sent with the request, with no login, and nothing here enforces the expiry.
- **Sandbox commands are screened by pattern.** A host the pattern finds that is not on a short list is denied, and so is a command its credential pattern matches. The limit: it judges the first 200 characters, a bare address such as 8.8.8.8 after `curl` passes, and other spellings slip by. Real control belongs at the network.

![A deploy denied after the agent read a planted comment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dev-agent-mcp-governance/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[MCP client] -->|POST /mcp with agent token| A[FastAPI app]
  B[Browser page] --> A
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
cd projects/dev-agent-mcp-governance
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m devgate.evaluate         # labelled decisions, exits 1 on a miss
pytest -q
uvicorn devgate.api:app --reload   # http://127.0.0.1:8000
```

With `LLM_GATEWAY_URL` set, tasks go to `/v1/chat/completions` there, with no API key or model name. If it does not answer, keyword rules pick the call and the page says so. A wrong address or an oddly shaped reply can fail the request.

## Technical details

- **Identity:** `/mcp` needs a token signed for that agent. The page's own routes take an agent name with no token, and a public route hands out a token for any agent. This is a demo.
- **Deploys:** a production deploy can be approved by any listed person but the agent's owner.
- **Log:** each entry stores a hash of itself and the one before. It holds up to 100 entries, in memory, and **Start over** clears it.
- **Not included:** a database, user accounts, a real sandbox or real cloud access.
