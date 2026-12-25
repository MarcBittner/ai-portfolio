# CJIS and SOC 2 Readiness Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cjis-soc2-readiness-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that stores case evidence for police agencies has to show auditors and those
agencies that the data is protected. This app shows which security controls would pass
today, what blocks the rest, and what can be told to the person asking.

**Live demo: [cjis-soc2-readiness-desk-demo.tanglement.dev](https://cjis-soc2-readiness-desk-demo.tanglement.dev)**

The company, its staff, laptops and evidence are invented.

![Sixteen controls with their status and framework references](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cjis-soc2-readiness-desk/docs/main.webp)

## Try it

1. Start on **Audit readiness**. The four cards show 4 of 16 controls ready. Failing controls come first, each with what is wrong.
2. Open **Identity and devices**. Press **Disable account**, then **Turn on encryption**. The first card moves to 6 of 16.
3. Open **CJIS roadmap**. Open gaps are listed by quarter, with an owner, weeks of effort and a first action or the fault.
4. Open **Auditor requests** and press **Draft answer** under R4. If a model draft fails the check, you see why, the rejected text and an answer written by rules.
5. Return to **Audit readiness**. Press **Collect now** on the old training report. That control still fails, because one person's training is overdue. Then press **Reset sample data**.

## Screens

| Screen | What it does |
|---|---|
| Audit readiness | Each control's status, framework references, evidence age and the CSV auditor packet |
| Identity and devices | Access review, offboarding, multi-factor sign-in, fingerprint checks, training and laptop settings |
| CJIS roadmap | Open gaps ordered by severity and effort, failing ones counted double |
| Auditor requests | Questions from an auditor, an agency and a customer, with drafted answers |

## How the AI is kept honest

- **The prompt's facts come from the linked controls.** The model gets an instruction, the question and one fact line per control, and the page prints those lines under the answer. What the model already believes can still shape its draft.
- **A draft has to cite evidence from the request.** A draft that cites none is rejected, as is one citing outside evidence in the usual id form. The check does not prove that the evidence supports the sentence.
- **A gap has to read as a gap.** A sentence citing a failing control's evidence needs a word such as gap, not or no. This is word and punctuation matching, so wrong drafts can pass.
- **Numbers are compared with the facts.** A plain number such as 97, found nowhere in the fact lines, rejects the draft. The match is by text, so part of a date counts. Numbers with commas, in words or joined to letters can slip through.
- **Rules write the answer when the model cannot.** This covers a rejected draft and no gateway. Some error replies or unexpected shapes can still fail the request.

![A rejected model draft, with the reason and the answer written by rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cjis-soc2-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[Control engine: checks and evidence age]
  E --> D[(Per-visitor copy of the sample company)]
  A --> R[Model draft, then check]
  R --> G[LLM gateway, optional]
  R -->|rejected or no model| T[Rule-written answer]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| State | In memory, one copy per visitor cookie |
| AI | Optional chat completions gateway, set with `LLM_GATEWAY_URL` |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Without a gateway the answers are written by rules.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn readydesk.api:app --port 8000
```

Then open http://localhost:8000.

## Technical details

- **Status rule:** a control fails if its check finds an exception or its evidence records a finding. Otherwise it is stale when evidence is older than its schedule, else ready.
- **Roadmap order:** severity divided by weeks of effort, with failing controls counted double. Quarters are counted as 13 weeks of effort across the whole list, and a gap goes where its effort ends.
- **Mappings:** control texts and SOC 2, CJIS 5.9 and NIST 800-53 references are paraphrased for the demonstration and are not an assessor's opinion.
- **Limits:** no real directory or compliance platform is connected. The date is fixed at 2026-12-15. The server keeps 300 visitor copies and caps draft requests that use the model at 20 for each.
- **Privacy:** a random cookie picks your copy, and its value is sent to the gateway as the visitor id. There is no sign-in.
- **Not included:** saving changes across a restart, or checking that a fix happened on a real system.
