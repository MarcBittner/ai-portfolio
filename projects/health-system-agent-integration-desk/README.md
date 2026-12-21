# health-system-agent-integration-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

A working-session desk for putting an AI agent into a health system. The example workflow is specialty-drug refills that missed their ship date. Staff today open four systems per case: the EHR, the claims and prior-authorization system, the specialty pharmacy and the patient CRM. The agent reads all four, says why the refill is stuck, and proposes a fix. A named person in the right role has to approve every write. All data is invented.

**Live:** https://health-system-agent-integration-desk.demo.tanglement.ai

## Try it in three minutes

1. Read the four systems and what the agent may do in each. Three are read-only; pharmacy and CRM accept one approved write.
2. Press **Investigate** on the first refill. The tool trace shows each call and what came back, with patient ids masked. The cause is authorization expired. Approve it as the prior-auth pharmacist; first try the wrong role and read the refusal.
3. Investigate the other five. Each has a different cause: a missing diagnosis code on the order, an address that differs between pharmacy and CRM, lapsed eligibility, an unsigned order, and one refill that is fine.
4. Tick the go-live checklist. Until the four blocking safety items are confirmed it says NOT READY.
5. Read the executive readout: what was stuck, what was fixed, and which repeated causes should become reusable platform components.
6. The audit log at the bottom chains every investigation and write by hash.

## Why it is built this way

- **Read first, write by approval.** The agent's tools read; the two writes each name an approver role and are logged.
- **Rules diagnose from what the systems return.** The cause is computed from the four tool results, not looked up by patient.
- **Client leads sign the go-live.** Security, compliance and operations each own checklist items; safety items block.
- **Deployments feed the platform.** Repeated causes are counted and mapped to a component worth building once.

## Run it

```bash
pip install -e ".[dev]"
uvicorn hsdesk.api:app --reload   # http://127.0.0.1:8000
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. Each browser session is held in memory.
- `systems.py` holds the invented records for the four systems. `agent.py` has the tool layer, masking and the diagnosis rules. `engagement.py` has the phase plan, checklist and readiness rule. `audit.py` is the hash chain.
- The agent is rule-based so results repeat exactly. In a real deployment the tool layer stays and a model chooses and orders the calls. The minutes-saved figures are planning constants, not measurements.
