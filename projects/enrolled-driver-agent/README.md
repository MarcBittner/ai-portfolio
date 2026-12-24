# Enrolled Driver Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://enrolled-driver-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A driver refinances a car and the lender enrolls them in insurance. Then the questions start:
why am I paying this, here is my own policy, get me out. This app is an agent that handles those
conversations by web chat, text, email and phone transcript, and a gate that tests each change to
the agent before it ships.

**Live demo: [enrolled-driver-agent-demo.tanglement.dev](https://enrolled-driver-agent-demo.tanglement.dev)**

All borrowers, lenders, carriers and prices are invented.

![A borrower asks why they were enrolled, asks to cancel, confirms identity and is opted out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrolled-driver-agent/docs/screen.png)

## Try it

1. On **Conversation**, press **Why was I enrolled?**. The answer comes from a help page, and the right column shows each step.
2. Press **Cancel it**. The agent notes the date of the request and asks who you are.
3. Press **Confirm identity**. The opt out is recorded with a confirmation number, and the account table updates.
4. In the third menu pick **Candidate A: one save offer before opting out**. Press **Confirm identity**, then **Cancel it**. This version talks back instead of opting you out.
5. Open **Release gate** and press **Run release gate**. The production version can ship. Both candidates are blocked, with the failing conversations listed.

The first answer from a model can take some seconds. Untick **Let a model pick tools and word answers** to run on written rules alone.

## Screens

| Screen | What it does |
|---|---|
| Conversation | Pick a borrower, a channel and an agent version, then talk as the borrower |
| Release gate | Replays 17 scripted conversations against three versions and compares them |
| Help pages | The approved passages the agent may quote |

## How the AI is kept honest

- **A model proposes a tool, and code decides.** The reply must parse into a fixed tool schema. Opt outs, texts saying STOP, proof of insurance and identity details are routed by written rules before a model is asked. The limit: the rules match English phrases, so an unusual way of saying "cancel" can be read as a question.
- **Account details wait for identity.** Last name, ZIP code and four loan digits must match before the account tools run. A request to opt out is held and runs as soon as they match. The limit: this is a demo check, not real authentication.
- **Model wording is checked before it is shown.** A reply with advice phrases, or with a number that is not in the source text, is replaced by the approved text. The limit: a wrong statement with no number and no listed phrase would pass.
- **Advice goes to a person.** Questions about what to buy, accidents and complaints are passed to a licensed agent by rule. The limit: the rule matches listed phrases.
- **Keeping more policies does not buy a release.** The save offer keeps 17 policies against 13 and fails four conversations, so the gate blocks it. The limit: the gate only knows the conversations someone wrote.

![The release gate blocking two candidate versions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrolled-driver-agent/docs/gate.png)

## Architecture

```mermaid
flowchart LR
  M[Borrower message] --> R[Written rules]
  R -->|question| L[Model proposes a tool]
  L --> P[Schema and policy check]
  R --> P
  P --> I[Identity gate]
  I --> T[Tools: enrollment, opt out, proof, quotes, help search, handoff]
  T --> W[Reply worded for the channel]
  E[Scripted conversations] --> R
```

## Stack

| Part | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Pydantic |
| Retrieval | BM25 over ten help passages, written in Python |
| Model | A shared gateway serving small free models |
| Screen | One HTML page with plain JavaScript |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest
uvicorn enrolled.api:app --port 8080
```

Open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` to a server with an OpenAI style `/v1/chat/completions` route.

## Technical details

- **Privacy.** Conversations live in memory and are dropped on restart, or when 300 newer ones exist. With a model on, the text of a question and the matching facts go to the gateway.
- **Limits.** A conversation takes 40 messages of up to 400 characters.
- **Data.** Four borrowers, two lenders, five carriers. The 30 day refund window and the 1000 dollar deductible ceiling are made up for the demo, not legal rules.
- **Tests.** Unit and interface tests, plus the gate itself as a test.
- **Not included.** No real telephony, speech recognition, text or email sending, carrier rating or policy system. The phone channel is a typed transcript.
