# healthcare-agent-engagement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

A working session for a forward-deployed engineer taking an AI agent into a health system. One fictional client, one workflow: specialty-drug refills that missed their ship date. The desk runs the engagement end to end — the pre-sales demo over the EHR, claims, specialty pharmacy and CRM; the requirements inventory; the integration design and architecture diagram; the system contract checks; the go-live gate; the post-launch readout; and the client session brief for the room you are about to walk into. Every write needs a named approver in the right role. All data is invented.

**Live:** https://healthcare-agent-engagement-desk-demo.tanglement.dev

## Try it in three minutes

1. **Engagement at a glance.** Six gates from pre-sales demo to post-launch. The first screen names the next gate and what it needs.
2. **Pre-sales demo.** Read the four systems and what the agent may do in each. Press **Investigate** on the first refill: the tool trace shows each call and what came back, with patient ids, names, phones and addresses masked. The cause is authorization expired. Enter an approver name and approve as the prior-auth pharmacist; first try the wrong role and read the refusal. Work the rest of the queue if you like: each case has a different cause, and one is fine.
3. **Requirements.** Read the integration inventory: each system, its interface (FHIR R4, X12 278/837, NCDP SCRIPT, REST), its owner, its access and the PHI fields it holds. Press **Confirm inventory**.
4. **Solution design.** Read the architecture diagram: four client systems feed one tool boundary, the agent proposes writes through a named approver gate, and the audit log records both. Record the five design decisions — or press **Use recommended options** — and watch refused options stay marked with the reason. The review reads DESIGN READY only when every recorded decision passes its control.
5. **Integration.** Press **Run contract checks**. Each read tool is called on a sample record: the fields the workflow needs must come back, and the result shown must contain no raw identifier.
6. **Go-live.** Tick the four blocking controls. Until PHI masking, minimum fields, named-approver writes and audit are confirmed it says NOT READY.
7. **Post-launch readout.** What was stuck, what was fixed, and which repeated causes should become reusable platform components.
8. **Lead the client session.** Pick an audience — C-suite steering committee, clinical operations, or security and compliance. The desk builds a working-session brief from the state above: agenda with minutes, where the engagement stands, what the demo showed, decisions needed with the recommendation, risks and open items, controls with evidence, and talking points.
9. **Audit log.** Every investigation, approved write, decision, contract run and brief is chained by hash.

## Why it is built this way

- **Read first, write by approval.** The agent's tools read; the five writes each name an approver role and run only after a named person in that role approves.
- **Rules diagnose from what the systems return.** The cause is computed from the four tool results, not looked up by patient, so the same logic travels to the client's own records.
- **One masking boundary.** Identifiers, phones and addresses are replaced at the tool boundary before any trace, log, response or brief sees them.
- **The server holds the gates.** Design review, contract checks and go-live readiness are computed from recorded state, not from the browser.
- **Deployments feed the platform.** Repeated causes are counted and mapped to a component worth building once.
- **The session brief is generated from the same state you just worked.** It cannot claim a gate passed that the desk has not recorded.

## Run it

```bash
pip install -e ".[dev]"
uvicorn hcedesk.api:app --reload   # http://127.0.0.1:8000
pytest -q
```

## Technical details

- Python 3.11, FastAPI, Pydantic, one static page, no database and no build step. Each browser session is held in memory (`MAX_SESSIONS` with oldest-first eviction).
- `systems.py` holds the invented records for the four systems plus interface, owner and PHI metadata. `agent.py` has the tool layer, masking and diagnosis rules. `design.py` has the five decisions with the control each option passes or fails, the architecture diagram data, and the four contract checks. `engagement.py` has the six phase gates, go-live checklist, repeated-cause components and planning minutes. `session_brief.py` builds the audience briefs. `audit.py` is the hash chain.
- The agent is rule-based so results repeat exactly; a language model is not called. The design decision for model use is recorded as a choice the client signs, and the recommended option keeps deterministic rules on every gate.
- The minutes-saved figure is a planning constant per cause, not a measurement. All clients, patients and records are fictional.
- Endpoints: `GET /health`, `GET /api/overview`, `POST /api/investigate`, `POST /api/approve`, `POST /api/inventory/confirm`, `GET /api/design`, `POST /api/design/decide`, `POST /api/integration/run`, `POST /api/golive`, `GET /api/engagement`, `GET /api/readout`, `POST /api/session_brief`, `GET /api/audit`.
