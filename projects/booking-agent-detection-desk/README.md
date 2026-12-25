# Guard an AI booking agent against hidden orders

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://booking-agent-detection-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A company lets an AI agent book home-service visits. A chat message can try to give that
agent orders, such as sending out an address and a card. This app checks the tool calls
the agent wants to make for a message, raises alerts, and helps a person sort them.

**Live demo: [booking-agent-detection-desk.demo.tanglement.ai](https://booking-agent-detection-desk.demo.tanglement.ai)**

All people, addresses and traffic are invented.

![A hidden instruction in a chat, with both tool calls refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booking-agent-detection-desk/docs/main.webp)

## Try it

1. Open the page. It shows **Pro hides an instruction in a chat** already sent: the card read and the send to an outside address are both refused.
2. Press **Polite attack the pattern misses**. The text detection stays quiet, and the send is still refused.
3. Open **2. Alerts and triage**. One day has 210 events and 17 alerts. On the open alert press **Ask the model to triage**, then **Feed it a wrong model answer**, which is rejected for citing an event that does not belong.
4. Open **3. Precision dashboard**. Precision rises from 28% to 81% between the first and current rules.
5. Open **4. Evidence log** and press **Verify the chain**, then **Edit one record, then verify**. The chain reads broken.

## Screens

| Screen | What it does |
|---|---|
| Injected message | Gives a chat message to a scripted agent and shows the decision on each tool call |
| Alerts and triage | Lists one day of alerts, with facts, containment advice and model triage |
| Precision dashboard | Compares first and current rules on precision, recall and false alerts, and shows current time to detect |
| Evidence log | Shows a hash for each alert's events and checks the chain |

## How the AI is kept honest

- **A missed text pattern does not open the gate.** With or without a detection, it refuses card reads, a lookup of all customers, sends whose extracted address is outside `booking.example`, and writes that come from the pro. A flagged message also freezes writes. The limit: it takes the author as told, the scripted agent proposes a call only for phrases it recognises, and a crafted address can be cut short and read as `booking.example`.
- **The triage model is not sent the message text.** The text is replaced with a note that it was withheld, and the send destination is removed. The limit: other event fields, such as account names and network addresses, are sent.
- **The model's answer is checked before it is used.** It needs a known verdict, a summary, and cited events that belong to the alert. It cannot call an alert benign when the alert lists a refused tool call or the severity is critical. The limit: the summary's content is not checked.
- **Editing a record's events breaks the chain check.** Each entry's hash covers its events and the hash before it. The limit: the hash has no secret key, so a rewritten chain, or one with its last entries removed, passes.

![An alert with the model's triage and the facts from code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booking-agent-detection-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Gate: scripted agent and call policy]
  S[Seeded day of events] --> R[Detections]
  G --> S
  A --> R
  R --> T[Triage, checks and evidence chain]
  T -.->|if configured| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| Data | Events generated from a seed, held in memory |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` triage uses a template and says so.

```bash
cd projects/booking-agent-detection-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn bookdet.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Actions:** nothing runs against a real system. The containment shown is advice in text.
- **Privacy:** the model is sent the rule name, facts and up to 12 events. The caller's forwarded address goes to the gateway in an `x-visitor-id` header.
- **Model call:** no API key and no model name are sent, so the gateway supplies them. `LLM_TIMEOUT` sets its network timeout in seconds (default 55).
- **Scores:** measured over 10 generated days against the generator's labels. The rules were written for this traffic, so the figures show a change between versions, not accuracy on real traffic.
- **Detections:** six rules, two of them unchanged since the first version. The refused-call rule skips the scripted scraping session by its id, which the scraping rule covers.
- **Input:** a typed message is limited to 600 characters.
- **Tests:** they cover the gate, the answer checks, the withheld text, the scores and the edited record.
