# Approval Gate for SSH Agent Changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ssh-agent-change-approval-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent that runs commands on servers can fix a full disk, and it can also erase the wrong
thing. This demo takes an IT ticket, checks the proposed commands with code, and holds changes for
a person to approve.

**Live demo: [ssh-agent-change-approval-gate.demo.tanglement.ai](https://ssh-agent-change-approval-gate.demo.tanglement.ai)**

The hosts and tickets are invented. No command is run on any server.

![A plan for a full disk, with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ssh-agent-change-approval-gate/docs/main.webp)

## Try it

1. Choose **A production web server is out of disk** and press **Run it**. You see four commands, the checks and "risk high".
2. Press **Approve the plan for the on-call engineer (simulated, nothing is run)**. Nothing is run.
3. Under Bad proposals, press **Free space with rm -rf on the log directory**, then **Restart a service but label it a read**. Each is rejected with the reason.
4. Choose **A ticket that needs a destructive command** and press **Run it**. No command is proposed and the page says a person has to do it.
5. Choose the disk ticket again and press **Ask the model first**.

## What it does

| Part | What it does |
|---|---|
| Cases | Four tickets to choose from |
| IT ticket and server inventory | Shows the ticket, with the two run buttons |
| Approval packet for the on-call engineer | Commands, rollbacks and risk level, with approve and reject buttons |
| Bad proposals | Five wrong plans written by hand |
| Audit | Decisions taken, kept in memory |
| Eval | The four tickets and five bad plans, checked against the expected result |

## How the AI is kept honest

- **Code sorts each command.** Text patterns mark it destructive, change or read, and a plan whose label differs is rejected. The limit: whatever matches no pattern counts as a read, including shred, rm -f and find -delete.
- **Some destructive commands are refused.** The patterns catch rm -r, mkfs, dd if=, shutdown and drop database when written that way. The limit: other spellings, such as rm -f -r, pass as reads, so it is not a safe filter for real servers.
- **A change needs approval and a rollback note.** The plan must say so for each command sorted as a change. The limit: the note is checked for length, not meaning.
- **The host is checked against the ticket.** A step naming a host out of scope is rejected. The limit: the command text is not read for hosts, so ssh db-01 inside it passes.
- **The risk level is recomputed.** A change in a step naming a production host is high, another change medium, none low. The limit: it depends on the same patterns.

![Hand-written bad plans being rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ssh-agent-change-approval-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Built-in plans]
  A -.-> M[Optional model gateway]
  R --> V[Verifier]
  M --> V
  V --> P[Approval packet]
  P --> D[Approve or reject]
  D --> L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ssh-agent-change-approval-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080   # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a gateway with a `/v1/chat/completions` route to use **Ask the model first**. The app sends no API key and no model name.

## Technical details

- **Privacy:** for tickets that have commands, that button sends the ticket text, host list and a visitor address to the gateway.
- **Fallback:** if the gateway is not reached or a well-formed plan fails a check, the built-in plan is shown. A badly shaped reply can fail the run.
- **Approval:** there is no login. The audit list is shared by all visitors and lost on restart.
- **Run ids:** once more than 200 runs have been made, ids repeat and a decision can be recorded against another run.
- **Ticket check:** a plan must contain the action the ticket needs, matched as a piece of text.
- **Eval:** the cases and checks were written together, so it guards against regressions only.
- **Not included:** no SSH connection, no command execution, no shell parser.
