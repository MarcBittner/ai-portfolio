# What can an AI agent do after its owner leaves?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ownerless-agent-access-handover.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Authlib](https://img.shields.io/badge/Authlib-1.10-4B5563)](https://authlib.org/)

A security team runs AI agents. The person who answered for one of them left yesterday, and
the agent still works. This app shows what it can still do, stops
it, and hands it to a new owner with only the rights that owner confirms.

**Live demo: [ownerless-agent-access-handover.demo.tanglement.ai](https://ownerless-agent-access-handover.demo.tanglement.ai)**

All agents, people, accounts and alerts are made up.

![The five calls after a handover, each allowed or refused with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ownerless-agent-access-handover/docs/screenshot.png)

## Try it

1. Leave **Agent** on "Account lock agent" and press **What can it still do?**. Four of five calls are allowed, including the account lock.
2. Press **Pause the agent**. The same five calls run with the token it already holds, and all five are refused. A request for a new token is refused too.
3. Tick **May read alerts** and **May open tickets**, then press **Take over with the ticked rights**. Two calls are allowed. The old token and the former owner's copy of the password are refused.
4. Press **Check the history**. It says every line is unchanged, and that a line altered in a copy was flagged.

A token is a signed pass listing what the agent may do. **Start over** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Five calls | Read alerts, look up an account, lock it, open a ticket, close an alert |
| Pause | Withdraws the held token and stops new ones |
| Handover | Keeps or drops each right, adds none, changes the password |
| History | One list per agent, each line tied to the one before |

## Who runs it this way

[Microsoft Entra Agent ID](https://learn.microsoft.com/en-us/entra/agent-id/agent-owners-sponsors-managers) gives every agent identity a responsible person, called a sponsor. Its [governance overview](https://learn.microsoft.com/en-us/entra/id-governance/agent-id-governance-overview) says that when a sponsor leaves, sponsorship can be moved to their manager, through a [workflow task that an administrator sets up](https://learn.microsoft.com/en-us/entra/id-governance/agent-sponsor-tasks). This demo follows that: the new owner is the manager. It adds that the new owner confirms each right, after a pause. The pages read do not say what happens to tokens already issued, so the demo answers that with two public standards.

## Why it is built this way

- **A pause reaches tokens already handed out.** A signed token stays valid until it runs out. So each service also asks the sign-in server whether it is still good ([RFC 7662](https://www.rfc-editor.org/rfc/rfc7662)), on every call.
- **Withdrawn stays withdrawn.** The pause revokes the token ([RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)). Making the agent active again does not bring it back.
- **A handover can only narrow.** The server refuses a right the agent did not have, and an empty list. The next token carries only the kept rights, though the agent asks for its old list.
- **The calls are real HTTP.** Authlib checks the signature and claims ([RFC 9068](https://www.rfc-editor.org/rfc/rfc9068)), and no cryptography is hand written.
- **A changed history line shows.** Each SHA-256 fingerprint covers the one before. The page also sends the last fingerprint it saw, so lines cut off the end are noticed.

![A paused agent refused with the token it already held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ownerless-agent-access-handover/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI public app]
  A --> R[Registry and history]
  A -->|agent gets token, calls| S[Three services]
  A -->|client credentials, revoke| I[Sign-in server, Authlib]
  S -->|introspect| I
  I --> R
```

Sign-in server and services listen only inside the container.

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Web | FastAPI, served by Uvicorn |
| Sign-in and tokens | Authlib, with joserfc for signing keys |
| Page and data | One static HTML file; records in memory |
| Tests | pytest, over real HTTP to the loopback services, and Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ownerless-agent-access-handover
python3 -m venv .venv && . .venv/bin/activate
pip install -c requirements.lock -e '.[dev]'
ruff check src tests && pytest -q
python -m agenthandover
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in and no typed text. A cookie holds a random number that keeps each visitor's copy apart.
- **Limits:** tokens last one hour. The oldest visitor copy is dropped after 300, and a restart forgets them all.
- **Data:** the owner's last day is always yesterday (UTC).
- **Tests:** each verdict, steps out of order, forged tokens, many visitors, a silent service, a changed history.
- **Assumption:** the team lead is the right new owner, and the registry holds the agent's password, so it can revoke on its behalf.
- **Left out:** alert sorting, a language model, risk scores, charts and sign-in for people.
- **Main choice:** ask the sign-in server on every call. Not taken: very short tokens with no asking, where a pause waits until the token runs out.
- **The history check:** it is held by the same app that writes it. A real one would copy each fingerprint to a separate store.
- **At ten times the size:** a shared database for records and tokens, and a few seconds of caching on introspection, which delays a pause by that much.
- **People's data:** none is held. A real registry would name owners and needs that organisation's data protection review.
