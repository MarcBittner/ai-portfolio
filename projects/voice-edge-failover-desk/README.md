# voice-edge-failover-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

An incident desk for the edge of a cloud voice platform: SIP signaling and WebRTC media across three regions, each pool of session border controllers behind a different load balancer (F5 BIG-IP, Citrix ADC, Fortinet FortiGate). When call quality drops, the desk shows which region is breaching its targets, tests five failover options on a copy of the fleet, blocks the ones that drop live calls or overload a region, and writes the commands for the vendor in front of that region. Voice agent traffic counts in the load, so a usage spike from AI agents shows up as capacity pressure.

**Live:** see the link in the repository's project list. Everything is synthetic and nothing is applied.

## Try it in three minutes

1. Press the first incident (two US-East border controllers leak memory). US-East shows a MOS under 4.0, SIP 503s at 3.75% and an error budget burning 37.5 times too fast.
2. Read the five options. Draining the two bad nodes alone looks right but pushes the other two to 107% of capacity, so the gate blocks it. A hard restart drops 180 live calls and is blocked. Draining and moving 25% of traffic to the other two regions clears the breach at 80% peak utilisation and is recommended.
3. Press **Generate config** on the recommended option: F5 `tmsh` commands (US-East sits behind an F5). Try it on the blocked ones to see why the gate says no.
4. Press the second incident (WebRTC relay saturation in EU-West, behind a FortiGate): a plain drain is enough this time, and the commands switch to FortiGate syntax.
5. Press the third (load balancer health monitor flapping): call quality is inside the targets, so the desk recommends holding and fixing the monitor timers rather than draining anything.
6. Press **Write note**. A model words the on-call note from facts the code computed. A reply with a number that is not in the facts, or that says a change was applied, is rejected and a template is shown. The answer is labelled with the model tier that gave it.

## Why it is built this way

- Quality is computed, not guessed: a simplified ITU-T G.107 E-model turns delay and loss into MOS, and the SIP error rate is turned into an error budget burn rate.
- Options are tested on a copy of the fleet, so the numbers beside each option are measured, not claimed.
- The gate is plain code (85% utilisation ceiling, no dropped calls), and the model cannot change it.
- Commands are generated per vendor and are never applied.

## Technical details

Python 3.11, FastAPI, one static page. `src/vedge/model.py` holds the fleet, the E-model and the incidents; `plan.py` the options, gate, recommendation and vendor commands; `llm.py` the grounded note through the shared LLM gateway (`LLM_GATEWAY_URL`), falling back to a deterministic template. Endpoints: `GET /health`, `/api/incidents`, `/api/triage/{incident}`, `POST /api/config`, `/api/narrate`. Tests: `pytest` in `tests/`. Container: `Dockerfile` listens on `$PORT`.
