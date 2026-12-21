# custody-dfd-threat-modeler

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A threat-modeling workbench for a Bitcoin custody backend. You work on the data-flow diagram itself: every service, store and signer, and every flow between them, with the controls each one has today. The tool derives the STRIDE threats from that picture, scores them, says SHIP or HOLD for the design, and lists the single changes that remove the most exposure. Change a control and the whole model re-runs, so a security architect and a backend team can argue about the design with numbers in front of them.

Synthetic systems only: a fictional custody platform and a fictional Lightning payout add-on; no real chain, keys or funds.

## Try this (about 3 minutes)

1. **Load "Withdrawal path v1".** Customer app, withdrawal API, PSBT builder, signing service, ledger and node, as a team might first draw them. The verdict is HOLD: the signing key is not in an HSM, the signer has no policy checks and a single signature, and the unsigned PSBT can be swapped between builder and signer. Every threat shows its STRIDE class, likelihood × impact, the control that removes it and framework references.
2. **Press Apply on the top suggested change.** The list is computed, not written: each candidate change is applied to a copy of the design and the exposure re-measured. Read how much exposure it removed, and the "since you loaded it" line.
3. **Load "Withdrawal path v2".** The same path after review: mTLS, object-level authorization, field encryption, an HSM-backed 2-of-3 signer. One High threat is left: the ledger restore was never rehearsed. SHIP WITH CONDITIONS. Set `restore_tested` to true and it becomes SHIP.
4. **Load "Lightning hot wallet add-on"** (a new product, reviewed before build) and change `keys_in_hsm`, `quorum` or a flow's `signed` yourself. Download the register as CSV, or write the design review note.

## Why it is built this way

- **The diagram is the input.** Threats are generated per element: spoofing and tampering on flows into the key zone, information disclosure on stores and flows, elevation of privilege on processes and signers. Nothing is typed in by hand, so a new service gets a threat model the moment it is drawn.
- **Backend and data security are first-class.** Rules cover object-level authorization, input validation at trust boundaries, field-level encryption of personal data and balances, restore rehearsal, audit trails, least-privilege roles, HSM-held keys, signing policy and multisig quorum.
- **Exposure is a number you can move.** Likelihood rises when a flow starts on the internet; rating sets the due date (Critical 7 days, High 30, Medium 90, Low 180). The verdict is a plain rule: HOLD on any Critical or three Highs.
- **Mitigated stays visible.** A threat whose control is in place stays in the register as mitigated, so a reviewer sees what was considered, not only what is open.
- **No model in the loop.** Every verdict and score is deterministic and tested; there is nothing to hallucinate.

What it does not do: assess a real system, read infrastructure or cloud configuration, or replace a reviewer. The rules match the declared shape of a design; the framework references are a starter mapping, not an audit result.

## Run locally

```bash
cd projects/custody-dfd-threat-modeler
./run.sh setup
./run.sh serve   # http://127.0.0.1:8079
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, pydantic; no database, state lives in the request. Single static page, no build step.
- `model.py`: component and flow schema with allowed values, three sample designs, validation (unknown zone, kind, field value or flow endpoint is a 422).
- `engine.py`: 17 rules over flows, processes, stores, signers and external parties (OWASP API/ASVS, NIST 800-53 and CIS references); `analyze`, `next_changes` (applies each candidate change to a copy and measures), `compare`, CSV register and design-review note.
- API: `GET /health`, `GET /api/samples`, `GET /api/samples/{key}`, `GET /api/schema`, `POST /api/analyze`, `POST /api/apply`, `POST /api/compare`, `POST /api/register.csv`, `POST /api/review.md`.
- Tests: `tests/` (each signer control on its own, internet-exposure likelihood, suggested change removes exactly the measured exposure, sample verdicts, validation, exports, API round trips). CI: `projects-ci`.
