# denial-letter-intake-agent-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

The first workflow of a health-system AI engagement, run as a working session. Payer denial letters and specialty-pharmacy faxes arrive as free text. Staff retype them, then open the EHR, the claims system, the pharmacy and the patient CRM to find out what is really wrong. Here an agent reads the document, pulls out the fields, checks each claim against the four systems, and proposes a fix that a named person must approve. All data is invented.

**Live:** https://denial-letter-intake-agent-desk-demo.tanglement.ai

## Try it in three minutes

1. Read the four systems and what the agent may do in each. Two are read-only; pharmacy and CRM accept one approved write.
2. In the inbox press **Read and investigate** on D-01. The extracted fields sit next to the masked letter, then the tool trace. Approve the renewal as the prior-auth pharmacist; first try the wrong role and read the refusal.
3. Work D-02 to D-04: a missing diagnosis code, lapsed eligibility, and a fax about a failed delivery that carries no denial code at all.
4. Open D-05. The letter says authorization is absent, but the systems show it was renewed and the claim paid. The agent says the letter disagrees with the systems and proposes nothing.
5. Open D-06, a damaged scan. The agent refuses to guess and sends it to a person without querying any system.
6. Tick the go-live checklist; five safety items block. Then set the monthly document volume in the executive readout and see the estimated hours saved and the repeated causes worth turning into platform components.
7. The audit log chains every read and write by hash.

## Why it is built this way

- **Extract, then verify.** A letter is a claim, not a fact. The cause is computed from the four systems, and the extracted reason is only compared with it.
- **Low confidence goes to a person.** A document without a readable patient id and reason is never guessed at.
- **Read first, write by approval.** Each write names an approver role and is logged.
- **Sizing from the session.** The readout scales the minutes you saw by the client's monthly volume, so the discovery call has a number to argue with.

## Run it

```bash
pip install -e ".[dev]"
uvicorn dlintake.api:app --reload   # http://127.0.0.1:8000
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. Each browser session is held in memory.
- `ingest.py` holds the invented documents and the extractor (regular expressions plus the payer reason-code map). `agent.py` has the tool layer, masking and the diagnosis rules. `engagement.py` has the phase plan, checklist and readiness rule. `audit.py` is the hash chain.
- The extractor and the diagnosis are rule-based so results repeat exactly. In a real deployment the same tool layer stays and a model reads the free text and orders the calls. The minutes saved are planning constants, not measurements.
