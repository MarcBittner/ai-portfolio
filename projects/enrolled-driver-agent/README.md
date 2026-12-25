# Enrolled Driver Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://enrolled-driver-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A lender adds car insurance to a refinanced loan, and the borrower asks why, sends proof of their
own policy, or wants out. This agent handles those messages, and a release gate replays scripted
conversations to say whether each agent version can ship.

**Live demo: [enrolled-driver-agent-demo.tanglement.dev](https://enrolled-driver-agent-demo.tanglement.dev)**

All borrowers, lenders, carriers and prices are invented.

![A borrower asks why, asks to cancel, confirms identity and is opted out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrolled-driver-agent/docs/main.webp)

## Try it

1. On **Conversation**, press **Why was I enrolled?**. The answer comes from a help page, and the right column shows each step.
2. Press **Cancel it**. The reply says the request is noted and asks who you are.
3. Press **Confirm identity**. You get a confirmation number, and the account table updates.
4. In the third menu pick **Candidate A: one save offer before opting out**. Press **Confirm identity**, then **Cancel it**. This version talks back instead of opting you out.
5. Open **Release gate** and press **Run release gate**. The production version can ship, and both candidates are blocked.

Untick **Let a model pick tools and word answers** to run on written rules alone.

## Screens

| Screen | What it does |
|---|---|
| Conversation | Pick a borrower, a channel and an agent version, then talk as the borrower |
| Release gate | Replays scripted conversations against three versions and compares them |
| Help pages | The approved passages the agent may quote |

## How the AI is kept honest

- **Written rules go first.** A model is asked about tools when the rules pick a help search or a policy lookup. The rules match English phrases, so "Can you cancel my policy?" is read as a policy question, not a request to leave.
- **The production version waits for identity.** Last name, ZIP code and four loan digits must match before policy details, quotes, proof or an opt out. Candidate B skips this on text and phone. Wrong guesses are not counted; a conversation stops after 40 answered messages, and a new one starts fresh. Only one request is held: asking about your premium after "cancel it" drops the cancellation.
- **Model replies are screened.** A reply is replaced by the approved text if it is empty, over 600 characters, contains a listed advice phrase in any letter case, even inside a longer word, or states ordinary digits not in the source. A curly apostrophe or a double space gets past the list. A handoff reason the model writes is shown unchecked.
- **Some messages go to a licensed agent.** Listed words for accidents, complaints and advice send them there, unless an earlier rule matches. "Should I cancel?" is treated as an opt out, and "I wrecked my car" matches no accident word.
- **Keeping more policies does not buy a release.** The save offer keeps 17 policies against 13 and fails four conversations, so the gate blocks it. The gate knows the conversations someone wrote.

![The release gate blocking two candidate versions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrolled-driver-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  M[Borrower message] --> R[Written rules]
  R -->|help or lookup| L[Model proposes a tool, optional]
  L --> P[Schema and override check]
  P --> I[Identity gate]
  R --> I
  I --> T[Tools]
  T --> W[Reply worded for the channel]
  T -->|help or policy text| D[Model draft, optional]
  D --> C[Reply check]
  C --> W
  E[Scripted conversations] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Retrieval | BM25 over ten help passages, written in Python |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Screen | One static HTML page |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/enrolled-driver-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn enrolled.api:app --port 8080
```

For model text, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Privacy:** conversations live in memory and are dropped on restart, or when 300 newer ones exist.
- **Limits:** messages are up to 400 characters.
- **Opt out dates:** the refund is judged on the day the conversation started.
- **Data:** four borrowers, two lenders, five carriers. The 30 day refund window and the 1000 dollar deductible ceiling are made up, not legal rules.
- **Model failures:** with no server, an HTTP error or the offline tier, rules and approved text are used. A reply whose content is null causes a server error.
- **Tests:** 11 tests, including the release gate and the reply check.
- **Not included:** real telephony, speech recognition, text or email sending, carrier rating or a policy system. The phone channel is a typed transcript.
