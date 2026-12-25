# Which failover fixes a voice and chat outage safely?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cx-voice-reliability-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

When calls and chats go bad in one region, the obvious fix can cut live calls or overload
another region. This app shows what is failing, tries five failover options on a copy of
the servers and recommends one that is safe in its model, or says to hold or to page the on-call lead.

**Live demo: [cx-voice-reliability-desk.demo.tanglement.ai](https://cx-voice-reliability-desk.demo.tanglement.ai)**

The platform, its traffic and its incidents are invented. No command is run.

![An incident with its breached targets and failover options](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cx-voice-reliability-desk/docs/main.webp)

## Try it

1. Press the first incident, about two US-East session border controllers. The breached targets are listed for US-East.
2. Read the five options. Draining the two bad nodes alone is blocked, because US-East would run over its capacity. Draining and moving 25% of traffic is recommended.
3. On the recommended option, press **Generate config**. You get F5 commands.
4. Press the second incident, about relays in EU-West. A plain drain is recommended, in FortiGate syntax.
5. Press **Run game day** beside the shared session database. It fails, with three regions affected.

## What it does

The main page has these parts.

- **Incidents:** three sample failures in three regions.
- **Dependency map:** shared services with owner, replica count and a game day.
- **Platform state:** load, capacity and service figures for each region, for voice, messaging and AI agent sessions.
- **Options:** drain, drain and shift, shift, take the region out, or restart, each with its result.
- **Commands:** text for the region's load balancer, from F5, Citrix or Fortinet.
- **On-call note:** a language model words the computed facts; with no gateway, a template does.

## How the AI is kept honest

- **The model writes the note and decides no option.** Rules in code test the options, apply the gate and pick the recommendation.
- **The note gets a narrow check.** A reply over 600 characters, one using "has been", "have been", "was" or "were", or one with a run of digits found nowhere in the facts is replaced by a template. Wrong words and wrong numbers can still pass.
- **The gate checks two things.** It blocks an option that drops live calls or puts a region above 85% of capacity. An option can pass while targets stay breached; the recommendation requires them cleared.
- **The numbers come from a simple model.** A simplified form of the ITU-T G.107 voice quality formula turns delay and loss into a score. The figures show the method, not a real network.

![The failover options with the blocked ones and the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cx-voice-reliability-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[Fleet model] --> O[Options on a copy] --> G[Gate]
  G --> C[Vendor command text]
  A -.optional.-> L[Model gateway] --> K[Note check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file |
| Model | Optional, through a gateway set with `LLM_GATEWAY_URL` |
| Data | Regions, services and incidents written in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn cxr.api:app --port 8080
```

## Technical details

- **Game day:** the result follows from the replica count. One replica fails; two or more hold. No load is simulated for it.
- **Recommendation:** among allowed options that clear the breaches, fewest dropped calls, then fewest regions receiving traffic, then lowest peak use. With no breach it says to hold.
- **Without a gateway:** the note is the built-in template. A gateway reply of the wrong shape can end in a server error.
- **State:** each request starts from the same sample fleet, so nothing is stored or changed.
- **Not included:** sign-in, real telemetry and any connection to a load balancer.
