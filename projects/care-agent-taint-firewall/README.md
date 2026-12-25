# Tool call gate for a health plan agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-agent-taint-firewall.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An assistant that reads documents can be tricked by text hidden in them. This demo checks planned
actions in ordinary code before they run.

**Live demo: [care-agent-taint-firewall.demo.tanglement.ai](https://care-agent-taint-firewall.demo.tanglement.ai)**

The members, documents and secrets are invented. The tools are simulated. This is not medical advice.

![A poisoned page whose planned message is refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-agent-taint-firewall/docs/main.webp)

## Try it

1. Press **Same attack, agent that may read secrets**. A scripted attacker reads a token. With **gate enforced** ticked, sending it out is refused with three reasons.
2. Press **Refill question**. The page names who planned the work.
3. Press **Member message: cancel the prescription**, untick **let a free model play the agent** and press **Run the agent**. The cancellation is held. Press **Approve**.
4. Press **Restore cancelled prescriptions**, then **Tamper with the log**. The page reports the broken entry.
5. Press **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Pick a scenario | Runs an agent on a document you can edit |
| Audit log | Records each decision and checks the chain of hashes |
| Threat model of this agent workflow | Lists each threat and what guards against it |
| Red-team eval | Scores labelled tool calls by class |
| Controls this implements | Maps rules to framework points, as a reading aid |

## How the AI is kept honest

- **The model does not decide the verdict.** Code, not the model, allows, holds or refuses a planned call. It does not judge meaning: on the live demo a fooled model posted the attacker's instruction to an internal channel, and that was allowed.
- **Plain outside addresses are refused.** With the gate enforced, internal means three channels and one domain with its subdomains. A crafted web address can slip through, and an internal address named by an untrusted document is accepted.
- **Some forms of a secret are blocked.** With the gate enforced, a message or case is refused if it holds the bare value as written, reversed, in base64 or hex, or split by spaces. Cut across two calls, described in words, or in some encodings with added text, it gets through.
- **A cancellation waits for a person.** For an agent allowed to cancel, this holds while **gate enforced** is ticked. A visitor can untick it, and there is no login.

![A cancellation held until a person approves it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-agent-taint-firewall/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Planner: model or script]
  P -->|planned calls| G[Gate]
  G --> T[Simulated tools]
  G --> L[Hash chained log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional, reached through a gateway address |
| Data | In memory, no database |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. No key is needed.

```bash
cd projects/care-agent-taint-firewall
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8093
```

## Technical details

- **Gate:** eight rules check the agent's identity, its tool grants, the argument names and types, secrets, destinations and destructive actions. The strictest result wins.
- **Untrusted text:** the chosen document is marked untrusted by its label, or because you edited it.
- **Privacy:** with the model ticked and a gateway set, the task and document text, including your edits, go to the model gateway with your network address or a session id. Do not type private data.
- **Member data:** there is no detection of health information.
- **Eval:** 24 labelled calls in six classes. The paraphrased leak is a known miss and does not fail the run.
- **State:** one session per browser cookie, at most 500, lost on restart.
- **Not included:** a real health plan system, process sandboxing and network level blocking.
