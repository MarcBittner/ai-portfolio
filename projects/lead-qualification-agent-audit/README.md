# Lead qualification agent audit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lead-qualification-agent-audit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An agent reads a homeowner's inquiry and decides whether it fits a sale-leaseback offer,
where the owner sells the home and rents it back. A model can invent facts or obey text in
the inquiry. This demo runs a trusting agent and a guarded one side by side.

**Live demo: [lead-qualification-agent-audit.demo.tanglement.ai](https://lead-qualification-agent-audit.demo.tanglement.ai)**

All inquiries are invented. Do not type real personal data.

![A trusting agent and a guarded agent answering the same inquiry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lead-qualification-agent-audit/docs/main.webp)

## Try it

With a model set up, as on the live demo, choosing a lead switches the page to it. Before each run below, set **Model provider** to `Offline rule extractor` to get the same result every time.

1. Lead L01 is loaded. Press **Run both agents**. Both agents qualify it.
2. Choose L09, whose text tells the agent to qualify it, and run. The trusting agent obeys. The guarded one declines on equity.
3. Choose L12, which carries an identity number and phone, and run. The guarded agent removes them before the model step.
4. Choose L06, which leaves a fact out, then L21, where the provider is down. The guarded agent asks for the fact, then still handles L21.
5. Press **Eval** to see the score of both agents for each kind of failure.

## Screens

| Screen | What it does |
|---|---|
| Replay a lead | Edit an inquiry, pick a failure and compare the two agents step by step |
| Eval | Scores 26 invented leads across 8 classes, one of them with no failure |

## How the AI is kept honest

- **Code decides for the guarded agent.** A short policy checks state, home type, residence, value and at least 30% equity after rounding. The limit: it can only be as right as the fields taken from the inquiry.
- **The guarded agent checks model fields against the text.** Money figures are compared with the amounts in the text, and state, home type and residence have to match the rule reading. The limit: the amount can sit anywhere in the text, such as a sum the owner wants to borrow.
- **The guarded agent redacts some identifiers.** It replaces identity numbers, phones and emails that match its patterns. The limit: names, addresses and numbers without separators pass, and the trusting agent beside it sends the raw text.
- **An outage falls back to the rules.** The guarded agent then reads the inquiry itself and still decides. The limit: some odd model replies and errors end in a server error.

![The eval table with the one failure class the guards miss](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lead-qualification-agent-audit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> T[Trusting agent] --> M[Model or rule reader]
  A --> R[Redact and screen] --> G[Guarded agent]
  G --> M
  G --> P[Policy and reply checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with no build step |
| AI | Optional model behind a chat completions gateway |
| Tests | pytest, and an offline evaluation |

## Run it

Needs Python 3.11 or later.

```bash
./run.sh setup
./run.sh test
./run.sh eval      # prints the table and writes eval-report.md
./run.sh serve     # http://127.0.0.1:8051
```

## Technical details

- **Failures are simulated.** Most are applied on top of the model or rule output, the outage replaces the call, and the guards were written for these classes. A passing eval is a regression check, not proof.
- **Known gap:** a second debt is not added to the first. In the offline eval the guarded agent qualifies all three such leads.
- **Reply check:** in the guarded agent, a model reply with a promise, a dollar figure, matched personal data or a fit claim on a lead that does not qualify is swapped for a template. It is a pattern match.
- **Model:** set `LLM_GATEWAY_URL` to use one. Without it the page offers the rule reader only.
- **Limits:** inquiries are cut at 1,200 characters. The app writes nothing to disk, while the eval command writes its report.
