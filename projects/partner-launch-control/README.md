# Go or no-go for a new API partner

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that opens its ordering system to a partner has to decide whether that partner is
ready to launch. This app walks one invented partner from a signed test order to a go or no-go,
with the open items listed.

There is no live demo at present; **Run it** below starts the app on your machine.

All companies and orders are invented, and the prices are sample values.

![The launch page with a signed test order and its refusals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-launch-control/docs/main.webp)

## Try it

1. The partner "Northwind Neobank" is selected. Press **1. Send and attack a signed order**. A correct order is accepted; a replay, a changed body and an old time stamp are refused.
2. Press **2. Break the webhooks**, then **3. Propose a breaking change**. You see missed service levels and two changed fields.
3. Press **4. Let an AI agent act**. The order is held until a person approves it.
4. Press **5. Go or no-go?**. The verdict is NO-GO, with each open item.
5. Press **6. Fix what is open, decide again**. It repairs the settings, approves the held order and shows GO.

## What it does

| Part | What it does |
|---|---|
| Signed sandbox | Takes test orders signed with a partner's sample secret |
| Webhooks | Simulates delivery of 120 events to a healthy or faulty receiver |
| Schema change gate | Compares field names, types and required flags, then marks changes breaking or safe and gives a release plan |
| Agent tools | Four tools, offered on the page and over the Model Context Protocol |
| Launch readiness | Reads risks from kickoff notes and scores the launch criteria |
| Eval | Scores the built-in rules against hand-labelled cases and lists misses |

## How the AI is kept honest

- **Code decides the verdict.** Any failed criterion gives NO-GO. The limit: the criteria look only at what you did in this sandbox.
- **The memo rewrite is screened.** A model rewrite is kept when it begins with the letters of the verdict, contains the first word of the partner's name and uses no digits the plain memo lacks. The limit: the words are not checked, including numbers spelled out.
- **The model adds risks and does not remove them.** Its finding needs a sentence copied from the notes and a risk type the rules did not already report. The limit: a model can pick the wrong type.
- **An agent's order waits for approval.** The one tool that writes is held, and the three that read need no approval, though each needs the right permission. The limit: the approval call has no sign-in.
- **Some requests are refused before a model sees them.** A pattern list catches some phrases, such as asking to reveal secrets. The limit: wording outside the list gets through to the model.

![A NO-GO verdict with the failed criteria](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-launch-control/docs/after.webp)

A signed order needs a known key with order permission, a matching signature, a time stamp
within 300 seconds and an idempotency key. A signature that already got through is refused
while your sandbox is kept.

A model is used when the app is given the address of a gateway. Without one, the built-in
rules and a templated memo are used, and the page says who answered.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Agent client] -->|MCP| A
  A --> S[Sandbox orders and webhooks]
  A --> G[Schema gate]
  A --> T[Agent tool gate]
  A --> L[Launch criteria]
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Screen | One HTML page with its script inline |
| Agent protocol | Model Context Protocol over HTTP |
| Model | A gateway with a chat completions interface |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/partner-launch-control
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn partner_launch.api:app --port 8080
```

Set LLM_GATEWAY_URL before the last command to use a model.

## Technical details

- **Privacy:** there are no accounts. A sandbox belongs to the id your browser sends, and the server keeps at most 200 of them.
- **Audit:** tool calls that reach the tool gate are kept in a list where each row carries a hash of the one before. It is held in memory, so a restart loses it.
- **Simulated:** webhook delivery runs on a made-up clock and sends nothing. With a gateway set, text you enter is sent to it.
- **Limits:** agent tokens and partner secrets are sample values written in the code.
- **Not included:** real partners, real filings, payments or sign-in.
