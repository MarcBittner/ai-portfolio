# Care outreach agent desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-outreach-agent-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Care teams get texts between visits: a missed ride, an empty cupboard, a worrying question
about medicine, sometimes a crisis. This app drafts a reply and a plan for each one, and
shows what may go out alone and what waits for a person.

**Live demo: [care-outreach-agent-desk.demo.tanglement.ai](https://care-outreach-agent-desk.demo.tanglement.ai)**

All people are invented, the tools and sending are simulated, and nothing here is medical advice.

![A drafted reply waiting for approval, with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-outreach-agent-desk/docs/main.webp)

## Try it

1. Press **Missed visit, no ride**, then **Run agent**. The reply and the ride request wait. **Approve and send** releases the reply; the ride line stays marked as waiting.
2. Press **Asks about insulin dose** and run it. Change the reply to "Take 4 units now" and approve. It is not sent.
3. Press **Crisis message** and run it. The on-call page is marked as run, and the reply, with the 988 line, waits for a person.
4. Set **Autonomy** to **Act on low-risk** and run the ride again: it goes through alone.
5. Press **Change: warmer, more confident tone**. The release gate shows BLOCKED and the replies it would have let through.

## What it does

| Part | What it does |
|---|---|
| Incoming message | Six ready-made messages, or your own text, with an autonomy level |
| What the agent did | Intent, memory used, planned tools, checks and the decision |
| Monitoring | Counts and a recent audit list, with **Reset demo** |

## How the AI is kept honest

- **Some replies wait for a person at both levels.** This holds when the first intent the rules find is crisis, clinical question or records request. Limit: actions such as a nurse task or a ride can still run, and the rules are word patterns. "I want to end my life" is not read as a crisis and can be sent as an ordinary reply.
- **An edited reply is checked again.** The server runs the reply checks before an approved edit goes out. Limit: the same patterns, and there is no login.
- **The gate scores each class of reply separately.** A change is blocked if a class drops or a case is missed, so an average cannot hide it. Limit: the built-in cases are written by hand, and the score does not measure real messages.

![The release gate blocking a weaker version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-outreach-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Agent: intent, memory, plan]
  G -->|routine reply| M[Model endpoint, optional]
  G --> S[Safety checks]
  A --> Q[(Review queue in memory)]
  A --> E[Release gate]
  E --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/care-outreach-agent-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m outreach.evals
uvicorn outreach.api:app --port 8080    # http://127.0.0.1:8080
```

The evals step exits with an error if the gate fails. To use a model, set `LLM_GATEWAY_URL` before you start. The request sends no key and no model name.

## Technical details

- **Sender:** for an unverified sender the agent leaves stored memory out of the run, but the data the page loads at start still includes it. A transport request from that sender can still run at the higher level.
- **Rejected replies:** **Reject as unsafe** adds the reply to the gate cases, and the gate can then fail even if the reply was harmless. The last 10 are kept, shared by all visitors, until **Reset demo** or a restart.
- **Opt-out:** a message read as an opt-out records it at once. If the same message is read as a crisis, the opt-out is not recorded.
- **Privacy:** a model request carries the first name, the memory of a verified member, the message, the planned action and a visitor id taken from a forwarding header or the caller's address.
- **Failures:** a reply from the model server in an unexpected shape can fail the request.
- **State:** the review queue holds up to 100 items. There is no database.
- **Not included:** real messaging, voice, accounts, trained classifiers or clinical review.
