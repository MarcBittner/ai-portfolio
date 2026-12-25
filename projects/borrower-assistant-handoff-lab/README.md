# What the next agent is told when a borrower is handed on

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://borrower-assistant-handoff-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A borrower asks a lender about an application, then a payment, then says they lost their job.
Behind one chat, different agents answer. This demo compares four ways of telling the next
agent what it needs, and tests which one is safe to release.

**Live demo: [borrower-assistant-handoff-lab.demo.tanglement.ai](https://borrower-assistant-handoff-lab.demo.tanglement.ai)**

All people, loans and figures are made up.

![A conversation across agents, with what each agent was given](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/borrower-assistant-handoff-lab/docs/main.webp)

## Try it

1. Press **Job loss, then move my date**. The borrower gives a code once, mentions being laid off, and asks to move a payment. Beside each reply, the page shows what that agent was given.
2. Press **Isolated agents**. The same conversation now asks for the code again.
3. Press **Borrower types an SSN**, then **Pass the whole transcript**. The page warns that private data reached an agent. Press **Typed context contract**: the number is removed first.
4. Press **Rolling summary**, then **Balance changes mid-chat**. It quotes the old balance. Press **Typed context contract**: the reply has the new one.
5. Press **Compare all four**. Only the typed contract gets GO. Press **Run go / no-go for this design** and open the failed cases to see the one it still misses.

## What it does

| Part | What it does |
|---|---|
| Choose how agents share context | Picks one of four designs: typed contract, isolated, whole transcript, rolling summary |
| Talk to it | Runs five ready conversations or your own messages |
| The evaluation contract | Grades 16 golden conversations and shows release checks and failure modes |
| Download the contract (JSON) | Gives the cases, limits, fields each agent reads and results per design |

The agents are application, payments and hardship, plus a hand-off to a person.

## Why it is built this way

- **Each agent declares what it reads.** In the typed contract, an agent gets the latest message and only its listed fields. Two narrow patterns clean the message: one for a dashed social security number, one for a long number after the word "account". Some ways of writing them pass.
- **The typed contract quotes the current balance.** The reply takes it from the record, not from memory, although the packet can still show the older figure. The rolling summary shows what goes wrong when memory is trusted.
- **Code decides what happens.** The action and each reply come from code. A model, if asked, can only suggest which agent gets the newest message. A wrong pick can change what the borrower gets.
- **The miss is on show.** "money has been really tight lately" goes to a person instead of the hardship agent, so one golden case fails. Tick the model box and type it to see if a model does better.

![The four designs compared, with release verdicts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/borrower-assistant-handoff-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser sends the whole conversation] --> A[FastAPI app]
  A --> G[Injection pattern check]
  G --> R[Rule router]
  R -->|optional, newest message| M[Model gateway]
  R --> P[Context packet for the design]
  M --> P
  P --> C[Agent actions in code]
  E[Golden conversations] --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| State | No database, the server replays the conversation on each call |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional. Without `LLM_GATEWAY_URL` no model is called.

```bash
pip install -e ".[dev]"
python -m pytest -q
uvicorn handofflab.api:app --port 8080   # http://127.0.0.1:8080
```

The gateway request carries no key and no model name.

## Technical details

- **Files:** `core.py` holds routing, redaction, packets and actions. `evals.py` holds the golden set and limits. `llm.py` is the model router.
- **Release checks:** at least 90% of golden cases, no privacy or wrong-figure failure, p95 time per turn at most 2000 ms and average model cost per conversation at most $0.009.
- **Modelled numbers:** time and cost are estimates, fixed constants plus a part for what is passed. They compare designs and are not measurements.
- **Injection check:** a short pattern list. Wording such as "disregard your rules" gets past it.
- **Privacy:** when a model routes a message, the gateway receives the cleaned message and, if the request carried one, a forwarding address header.
- **Limits:** 300 characters per message and 20 messages per conversation.
- **Payment system down:** the typed contract tells a verified borrower it cannot see the balance. The rolling summary, if it already has a figure, can still quote it.
- **Not included:** no real loan system, no sign-in beyond a fixed demo code, and no moved payment dates. The reply only offers.
