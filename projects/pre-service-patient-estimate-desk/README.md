# Pre-service patient estimate desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pre-service-patient-estimate-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Before a scheduled visit, a billing team wants to tell the patient what they will owe. The
insurer's answer arrives as coded X12 271 lines that are slow to read and easy to misread. This app
reads them, checks a benefit summary against them, and works out the patient's share of a sample
outpatient MRI.

**Live demo: [pre-service-patient-estimate-desk-demo.tanglement.dev](https://pre-service-patient-estimate-desk-demo.tanglement.dev)**

All patients, plans and numbers are made up.

![Checks, benefit summary and the estimate for a scheduled MRI](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pre-service-patient-estimate-desk/docs/estimate.webp)

## Try it

1. Keep **Active PPO, deductible partly met** selected and press **Run it**. Under **Pre-service steps** the patient owes about $560.00 for a $1,200 outpatient MRI. $400 of deductible remains, then 20% of the rest.
2. Press **Send the estimate to the patient (simulated)**. The **Audit** table records the approval. Nothing is sent.
3. Pick **Percent is what the patient pays** and press **Run it**. The estimate stops at $250.00, the out-of-pocket amount left.
4. Under **Bad proposals**, press **Read the patient's 30% as the plan's 30%**. It shows **REJECTED** and the two sets of numbers.
5. Pick **Out-of-pocket limit without a remaining amount** and press **Run it**. The amount reads "not reported" and the first step is a call to the payer.
6. Press **Ask the model first**. The page names the model that answered and says if code rejected its answer. This can take up to a minute.

## What it does

| Part | What it does |
|---|---|
| Cases | Five sample responses: active, coinsurance, terminated, missing amount, payer rejection |
| Run it | Builds the benefit summary with code, checks it and lists the next steps |
| Ask the model first | A small model proposes the summary and code checks it |
| Bad proposals | Five hand-made wrong summaries to try against the checks |
| Audit | Approve or reject decisions, with time, case and step count |
| Eval | Ten offline checks, shown on the page |

## How the AI is kept honest

- **Code rereads the same segments the model was given.** Coverage, the three plan shares, the deductible left, the out-of-pocket left and the call flag must match. The limit: the model's own sentence is shown in the data block but its numbers are not checked.
- **The bold summary is written by code.** It is built from the parsed values, not copied from the model. The limit: it is as right as the parser, which reads a small subset of the standard.
- **A missing amount stays missing.** A limit without a remaining figure gives no estimate and asks for a payer call. This covers the out-of-pocket amount. A deductible that was not reported is counted as zero.
- **A rejected model answer is not used.** The page shows the reason and falls back to the code answer. The limit: code checks fields, so it cannot judge whether the wording is helpful.

![A model answer rejected because its plan shares do not match the segments](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pre-service-patient-estimate-desk/docs/rejected.webp)

## Architecture

```mermaid
flowchart LR
  P[Sample 271 response] --> C[Parser]
  P --> M[Small model, optional]
  C --> D[Summary built by code]
  M --> V[Field checks]
  D --> V
  C --> V
  V --> E[Estimate and next steps]
  E --> H[Person approves or rejects]
  H --> A[Audit list]
```

## Stack

| Layer | Choice |
|---|---|
| Backend | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Front end | One static HTML page with plain JavaScript |
| Model | A chat endpoint named in `LLM_GATEWAY_URL` |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/pre-service-patient-estimate-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Open port 8080 on your machine. To run the checks:

```bash
pytest -q
PYTHONPATH=src python -m gate.evaluate   # exit code 1 if a check fails
```

Set `LLM_GATEWAY_URL` to turn on the model button. The rest works without it.

## Technical details

- **Privacy:** the samples hold no real person. The server keeps runs and the audit list in memory, and a restart clears them. The audit list is shared by visitors.
- **Parser** (`src/gate/domain.py`): EB01 1 is active and 6 is inactive. EB*C is deductible and EB*G is out-of-pocket, with EB06 29 meaning remaining. EB08 on EB*A is the patient's coinsurance. AAA means the payer rejected the request. DTP 349 is the end date.
- **Service types:** 98 office visit, 4 imaging, 5 lab. This is a simplified subset.
- **Estimate:** the remaining deductible first, then the patient's share of the rest, capped at the out-of-pocket amount left. The service and charge are fixed samples.
- **Tests:** the offline eval covers five cases and five wrong summaries.
- **Not included:** sending a real eligibility request, storage in a database, sign-in and real messages to patients. There is no React front end.
