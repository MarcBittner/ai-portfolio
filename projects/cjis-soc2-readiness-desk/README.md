# CJIS and SOC 2 readiness desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cjis-soc2-readiness-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Qwen2.5](https://img.shields.io/badge/model-Qwen2.5_on_CPU-5b5fc7)

A company that stores case evidence for police agencies has to show its auditors and those
agencies that the data is protected. This desk shows which security controls would pass today,
what blocks the rest, and what can honestly be told to the person asking.

**Live demo: [cjis-soc2-readiness-desk-demo.tanglement.dev](https://cjis-soc2-readiness-desk-demo.tanglement.dev)**

The company, its staff, laptops and evidence are invented.

![Sixteen controls with their status, mapped to SOC 2, CJIS and NIST 800-53](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cjis-soc2-readiness-desk/docs/readiness.webp)

## Try it

1. On **Audit readiness**, read the four cards. At the start, 4 of 16 controls are ready. Failing controls come first, each with the person or laptop behind it.
2. Open **Identity and devices**. Press **Disable account** for the person who left, then **Turn on encryption** for laptop LT-104. The first card moves to 6 of 16.
3. Open **CJIS roadmap**. The remaining gaps are listed by quarter, with an owner, the weeks of effort and a first action.
4. Open **Auditor requests** and press **Draft answer** under R4. A model writes a draft and a check reads it. If the draft fails, you see the reason, the rejected text and an answer written by rules.
5. Back on **Audit readiness**, press **Collect now** on the old training report, then **Download auditor packet**. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Audit readiness | Each control's status, its SOC 2, CJIS and NIST 800-53 references, and the age of its evidence |
| Identity and devices | Access review, offboarding, multi-factor sign-in, fingerprint checks, training, and laptop standards |
| CJIS roadmap | Open gaps in order of severity for each week of effort |
| Auditor requests | Questions from an auditor, an agency and a customer, with drafted answers |

## How the AI is kept honest

- **The model sees only the linked controls.** Its prompt holds the question and one fact line per control. The page prints those lines under the answer.
- **A draft has to cite evidence from the request.** A draft that names no evidence, or evidence from elsewhere, is rejected. The check does not prove the citation supports the sentence.
- **A gap has to read as a gap.** A sentence that cites a failing control's evidence must contain a gap word, and the draft must say who or what is affected. This is word matching, so a cleverly worded draft could pass.
- **Numbers come from the facts.** A number that is not in the fact lines rejects the draft.
- **The page still works without the model.** If no model answers, rules write the answer and the page says so.

![A rejected model draft, with the reason and the answer written by rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cjis-soc2-readiness-desk/docs/check.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[Control engine: live checks and evidence age]
  E --> D[(Per-visitor copy of the sample company)]
  A --> R[Draft check]
  R --> G[Model gateway: Qwen2.5]
  R -->|draft rejected or no model| T[Rule-written answer]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one static page with plain JavaScript |
| State | In memory, one private copy for each visitor |
| AI | A small Qwen2.5 model behind an OpenAI-style gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest for the engine, the draft check and the API; ruff |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the answers are written by rules.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
PYTHONPATH=src .venv/bin/uvicorn readydesk.api:app --port 8000
```

## Technical details

- **Status rule:** a control fails if its live check finds an exception or its evidence records a finding. Otherwise it is stale if evidence is older than its schedule, else ready.
- **Roadmap order:** severity divided by weeks of effort, with failing controls counted double. A quarter holds 13 weeks.
- **Mappings:** control texts and references are paraphrased for the demonstration and are not an assessor's opinion. CJIS numbers are policy areas of version 5.9.
- **Limits:** no real directory or compliance platform is connected. The date is fixed at 2026-12-15 so the sample stays coherent. At most 300 visitor copies are kept, and each gets 20 model drafts.
- **Privacy:** a random cookie picks the visitor's copy. API answers and the CSV download are marked `private, no-store`.
