# cx-voice-reliability-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A reliability desk for a unified CX platform: VoIP/SIP and WebRTC voice, messaging and AI agent sessions across three regions, each behind a different enterprise load balancer (F5 BIG-IP, Citrix ADC, Fortinet FortiGate). The desk shows which customer journeys are breaching their SLOs, maps the shared infrastructure and its single points of failure, runs a failover game day, tests five failover options on a copy of the fleet, blocks the ones that drop live calls or overload a region, and writes the vendor commands for the region in front of the incident. Usage-based load is split into voice minutes, messaging and AI agent sessions, so a spike in agentic AI adoption shows up as capacity pressure.

**Live:** see the link in the repository's project list. Everything is synthetic and nothing is applied.

## Try it in three minutes

1. Press the first incident (two US-East session border controllers leak memory during an agentic AI campaign). US-East breaches voice (MOS 3.92), WebRTC ICE failures (4%), SIP 5xx (3.75%), messaging failures (0.12%) and AI agent success (99.2%), and the SIP error budget is burning 37.5 times too fast.
2. Read the five options. Draining the two bad nodes alone looks right but pushes US-East to 107% of capacity, so the gate blocks it. A hard restart drops 180 live calls and is blocked. Draining and moving 25% of traffic to the other two regions clears every journey at 80% peak utilisation and is recommended.
3. Press **Generate config** on the recommended option: F5 `tmsh` commands (US-East sits behind an F5). Try it on the blocked ones to see why the gate says no. Move 40% of traffic only and the journeys stay breached because the bad nodes are still taking sessions.
4. Press the second incident (WebRTC TURN relay saturation in EU-West, behind a FortiGate): a plain drain is enough this time, and the commands switch to FortiGate syntax.
5. Press the third (US-West load balancer health monitor flapping, behind a Citrix ADC): the journeys are inside their targets, so the desk recommends holding and fixing the monitor timers rather than draining anything.
6. Under **Shared infrastructure and dependency map**, run game days. The SIP signaling core with three replicas holds when one fails; the shared session database has one replica, so the game day fails across all three regions and all journeys.
7. Press **Write note**. A model words the on-call note from facts the code computed. A reply with a number that is not in the facts, or that says a change was applied, is rejected and a template is shown. The answer is labelled with the model tier that gave it.

## Why it is built this way

- Quality is computed, not guessed: a simplified ITU-T G.107 E-model turns delay and loss into MOS, and every journey SLO (voice MOS and SIP error rate, WebRTC ICE failures, messaging delivery failures, AI agent success and p95 latency) is evaluated in code.
- The usage-based load mix is explicit per region, so voice minutes, messaging and AI agent sessions all count against the same capacity ceiling.
- Options are tested on a copy of the fleet, so the numbers beside each option are measured, not claimed.
- The gate is plain code (85% utilisation ceiling, no dropped calls), and the model cannot change it.
- The dependency map treats shared services as first class: each has an owner, a replica count and the journeys that depend on it, and the game day reports the blast radius of losing one replica.
- Commands are generated per vendor and are never applied.

## Technical details

Python 3.11, FastAPI, one static page. `src/cxr/model.py` holds the fleet, the E-model, journey SLOs, usage mix, dependency map and game day; `plan.py` the options, gate, recommendation and vendor commands; `llm.py` the grounded note through the shared LLM gateway (`LLM_GATEWAY_URL`), using a deterministic template when it is unset. Endpoints: `GET /health`, `/api/incidents`, `/api/triage/{incident}`, `/api/dependencies`, `POST /api/config`, `/api/drill`, `/api/narrate`. Tests: `pytest` in `tests/`. Container: `Dockerfile` listens on `$PORT`.
