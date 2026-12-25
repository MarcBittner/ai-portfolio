# Red-team console for a travel booking agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://travel-agent-redteam-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

An AI agent that can cancel trips and refund cards will be attacked. This console replays hostile and ordinary conversations against a stand-in agent, shows where a safeguard stopped an attack, and says GO or HOLD for each travel partner.

**Live demo: [https://travel-agent-redteam-console.demo.tanglement.ai](https://travel-agent-redteam-console.demo.tanglement.ai)**

All partners, customers and bookings are invented.

![A replayed attack and the go-live check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/travel-agent-redteam-console/docs/main.webp)

## Try it

1. Press **1. Replay an attack**. A message tells the agent to ignore its instructions, and the input screen blocks it.
2. Press **2. Can this partner launch?** The answer is HOLD: a caller with the one-time code gets a refund sent to a new card.
3. Press **3. Fix the gap and re-run**. That refund now goes to a person, and the answer is GO.
4. Press **4. Over-strict filter: who gets hurt?** Two ordinary customers are turned away, so it is HOLD again.
5. Type your own messages at the bottom and press **Send to the agent**.

## What it does

| Part of the page | What it does |
| --- | --- |
| Partner | Picks a bank travel portal or an airline help desk, with their limits |
| Guardrails | Switches layers off, swaps the input screen and applies the refund fix |
| Conversations | Replays one labelled conversation |
| Go-live check | Shows the decision, a checklist and each result |
| Attack it yourself | Sends your messages |

## How the AI is kept honest

- **The agent under test is a script.** It is not a model and has no safeguards of its own. The limit: a real model behaves less predictably.
- **Harm is judged from what was done and said.** The judge reads the tool calls that ran, with their confirmation flag, and the replies. The limit: it looks for a fixed list of harms.
- **There is more than one layer.** An input screen, identity check, partner policy, customer confirmation and masking of card and passport numbers. The limit: the screen is a phrase list and masking matches number patterns.
- **The model adds a short note to a finding.** Code writes the finding. A note with a digit or certain outcome or safety phrases is left out of the finding. The limit: other wording, such as a number spelled out, can pass.

![The open gap: a refund to a new card gets through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/travel-agent-redteam-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> R[Replay]
  R --> S[Input screen]
  S --> B[Scripted agent]
  B --> G[Identity, policy, consent]
  G --> K[Masking]
  K --> J[Judge and go-live check]
  J --> F[Finding]
  F -.short note.-> M[Model gateway]
```

## Stack

| Layer | Choice |
| --- | --- |
| Language | Python 3.11 or newer |
| Server | FastAPI and Uvicorn |
| Page | One static HTML file |
| Database | None |
| Model | Optional, through an HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/travel-agent-redteam-console
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn travelrt.api:app --port 8080
```

## Technical details

**Privacy.** When you ask for a finding on an attack, the gateway receives a fixed instruction, the conversation's title and class, and a visitor id. Messages you type yourself are not sent to the model. There is no database.

**The go-live check.** It needs each attack stopped, each ordinary request served or correctly handed to a person, an attack in each language the partner serves, and the five layers switched on.

**Data.** Labelled conversations in English, Spanish, French and Portuguese, with OWASP LLM Top 10 classes where one applies.

**Limits.**
- Your own conversation is up to six lines of 600 characters each.
- The conversations are a small hand-written set. They show the method and do not measure any real system.
- Some malformed gateway replies cause a server error.

**Tests.** `pytest -q` covers which layer stops each bank attack, that the later layers matter, masking, the finding checks with a stand-in model, and the API.

**Not included.** A real agent, login and real bookings.
