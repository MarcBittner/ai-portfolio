# SOC investigation agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soc-investigation-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security alert fires and an analyst has to work out what happened. This app gathers the
records, rebuilds the timeline and gives a verdict with the events behind it. Where the measured
record is thin, a person decides.

**Live demo: [soc-investigation-agent.demo.tanglement.ai](https://soc-investigation-agent.demo.tanglement.ai)**

All customers, users, machines and events are invented.

![An investigated signal with verdict, scope and evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc-investigation-agent/docs/main.webp)

## Try it

1. Press the first signal, SIG-101. The verdict is malicious, two machines are in scope, and the evidence ids jump to their events in the timeline.
2. Press the second signal. A command line holds a note telling an AI to close the case. It is highlighted and counts against the program.
3. Press the fourth signal. The evidence does not settle it, so the open questions are listed for an analyst. Press **Try to read another customer's data**. It is refused.
4. Press **Simulate a wrong model** and see the invented evidence rejected. Then press **Simulate model outage**.
5. Open **2 · What it may do alone**, then **3 · Gate a change** and try the four changes. The VPN lookup ships and the other three are blocked, with reasons.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Eight signals with verdict, scope, findings, timeline, summary, tool calls and audit trail |
| What it may do alone | For each kind of signal, whether closing and acting need an analyst |
| Gate a change | Replays four proposed changes on 222 labelled cases |

## How the AI is kept honest

- **Code decides the verdict.** On the Investigate tab, a score of 70 or more is malicious, 15 or less is benign, and the rest go to a person. The flags come with the invented events and the weights are set by hand.
- **The model is not given event text.** It gets the verdict and up to five findings, each with one id. A signal with a note matching one of three phrasings gets 40 extra points. Other phrasings add nothing.
- **A wrong citation can reject the summary.** It needs at least one id alone in brackets, and each such id must be in the timeline, or the text is struck through. A simple pattern looks for wording that contradicts a malicious verdict.
- **The tools read one customer's records.** The toolbox is bound to the signal's customer and refuses a request naming another. There is no sign-in, so a visitor can open each signal.
- **Acting alone needs a clean record.** It takes at least 20 such decisions on that kind of signal with none wrong. Mailbox rules have 16 actions, so those wait for an analyst.

![A simulated wrong model answer rejected by the citation check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc-investigation-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> I[Investigation plan and scoring]
  I --> T[Customer-bound toolbox]
  T --> E[Generated events]
  I --> N[Summary and citation check]
  N -.->|optional| M[Chat completions endpoint]
  A --> G[Autonomy rule and change gate]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file with inline script |
| Data | Events built in memory from fixed seeds, no database |
| AI | Optional chat completions endpoint for the summary |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/soc-investigation-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn socagent.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser. To have a model write summaries, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Plan:** the tool calls are fixed in code. The model does not choose them.
- **Scope:** other machines are found through a shared file hash or a logon flagged as using the same credentials.
- **Actions:** isolating, revoking and closing are simulated. Nothing outside the app changes.
- **Gate:** a change is blocked if it closes more attacks, raises more false alarms, finds fewer affected machines or improves no verdict or handoff.
- **Privacy:** a configured endpoint receives the findings and a visitor id taken from the request.
- **Audit:** each entry's hash includes the one before. The app shows the chain and does not check it.
- **Limits:** the labelled cases come from a generator in this project, so zero errors shows how the gate works, not how it would score on real records.
