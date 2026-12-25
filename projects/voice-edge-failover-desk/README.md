# Voice Edge Failover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://voice-edge-failover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When phone calls on a cloud voice service start to sound bad, the person on call has to move
traffic without cutting people off. This app tries the choices on a copy of the servers first and
shows what each would do.

**Live demo: [voice-edge-failover-desk.demo.tanglement.ai](https://voice-edge-failover-desk.demo.tanglement.ai)**

All servers, traffic and incidents are invented. Nothing is applied to any device.

![Failover options for a failing region, with blocked and recommended choices](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-edge-failover-desk/docs/main.webp)

## Try it

1. Press the first incident, about leaking US-East border controllers. US-East shows a call quality score (MOS) of 3.92, under the target of 4.0.
2. Read the options. Draining the two bad servers alone is blocked at 106.7% of capacity. Draining and moving 25% of traffic away clears the problem at 80% and is marked recommended.
3. Press **Generate config** on the recommended option. You get F5 commands.
4. Press **Write note**. A short on-call note appears, with a line saying what answered.
5. Press the third incident, the flapping health monitor. Call quality is inside the targets, and no option is marked recommended.

## What it does

The app has one screen.

- **Incidents:** three to pick from, in three regions.
- **Fleet right now:** score, packet loss, delay, SIP errors and load for each region.
- **Options:** drain, drain and move, move, take the region out, or restart, each with its effect.
- **Commands:** text for F5 BIG-IP, Citrix ADC or Fortinet FortiGate, by region.
- **On-call note:** a model or a template words the facts.

## Why it is built this way

- **Quality is computed.** A simplified form of the ITU-T G.107 E-model turns delay and packet loss into the score. It uses made-up loss and delay figures, not measured calls.
- **A plain rule blocks risky options.** An option is blocked if it drops live calls or puts a region above 85% of capacity. The rule does not check that the option fixes the problem, so a passing one can leave it in place.
- **Options run on a copy.** Each one changes a copy of the fleet, not the fleet itself. The fleet is a small model.
- **The model only words the note.** A reply with a run of digits that is not in the facts, or with "was", "were" or "has been", is swapped for the template. A wrong decimal, or a claim such as "the change is now applied", can pass.

![The vendor commands for the recommended option](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-edge-failover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[Fleet model and quality score]
  A --> P[Options, gate, commands]
  P --> M
  A -.note.-> G[Shared model gateway]
  G --> C[Number and wording check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Page | One static HTML file with a plain script |
| Model | An optional chat-completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/voice-edge-failover-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn vedge.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to let a model word the note. Without it the template is used.

## Technical details

- **Recommendation:** among options that pass the rule and clear the targets, the one that drops the fewest calls, moves traffic to the fewest regions and has the lowest peak load, in that order. With no target breached, none is marked.
- **Targets:** a score of at least 4.0 and SIP server errors at most 1%.
- **Live calls:** a restart or removal counts 90 dropped calls for each server it takes down.
- **Privacy:** there is no sign-in and no database. A note request sends the incident facts and a fixed instruction to the gateway, with a visitor header or the network address for rate limits.
- **Limits:** the commands are examples with example names and have not been run on a device.
