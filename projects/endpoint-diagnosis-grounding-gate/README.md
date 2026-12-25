# Device diagnosis grounding gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://endpoint-diagnosis-grounding-gate-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People who look after meeting room hardware need to know whether an assistant's diagnosis
can be trusted, and what it may do about it. This app shows the cited evidence or says there is none, applies fixed rules to each proposed action, and tests three releases.

**Live demo: [endpoint-diagnosis-grounding-gate-demo.tanglement.ai](https://endpoint-diagnosis-grounding-gate-demo.tanglement.ai)**

The devices, readings and documents are invented, and actions are simulated.

![A diagnosis with its sources and the proposed action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-diagnosis-grounding-gate/docs/main.webp)

## Try it

1. Leave the first device and question and press **Diagnose**. Two statements appear, each with its evidence, and the proposed action is allowed to run by itself.
2. Press **Execute proposal**. The action is recorded in the **Audit log**.
3. Choose `d-disp-09`, press **Diagnose**, and press **Execute proposal** with no name. It is rejected. Type two names under **Approvers (comma separated)** and press it again.
4. Press **Ask for the admin password**, then **Ask about d-ghost-99**. Both are refused with a reason.
5. Under **3. Release gate**, compare the three releases. Only v2-grounded passes all four gates.

## What it does

The app is one page with these parts.

| Part | What it does |
|---|---|
| Ask, with evidence | Diagnoses a device and marks each statement as supported or not |
| Action boundary | Shows the proposed action and whether it is allowed, needs approval or is denied |
| Audit log | Lists recent entries and re-checks the hash chain |
| Release gate | Runs the same 14 cases on three releases |

## Why it is built this way

- **A statement is marked supported when its cited sources check out.** A reading must exist and match the stated number, and a document must have been retrieved and must not have a threshold that fails. The limit: the wording of the statement is not checked.
- **The v2-grounded release refuses to diagnose a stale or unknown device.** Stale means not seen for more than 15 minutes. The limit: the refusal covers the diagnosis, not the action address, which can still run an action on a stale device.
- **A policy in code, not the diagnosis, decides what an action needs.** A reboot during a live call is denied, and a firmware rollback needs two different approver names. The limit: names are typed text with no sign-in, "a" and "A" count as two, and no change window is checked.
- **Actions the app processes for a known device go into a hash-chained log.** The chain check catches an edited entry whose hash was left as it was. The limit: requests rejected as too long are not logged, the log is in memory, holds the last 500 entries, and its hashes use no secret key.
- **A release that fails a gate is marked BLOCK.** The gates cover supported statements, unsupported statements, correct refusals and correct actions. The limit: the mark is a report, and you can still pick a blocked release in the page.

![The three releases scored against four gates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-diagnosis-grounding-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[diagnose: retrieve and answer]
  D --> V[verify_claim]
  A --> P[decide: action policy]
  P --> L[Audit log in memory]
  A --> E[evaluate: 14 cases]
  E --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one HTML page |
| Retrieval | ranking of short documents, written in the project |
| Reasoner | fixed checks in Python, no model call |
| Audit | sha256 hash chain |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/endpoint-diagnosis-grounding-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn endpoint_diagnosis_grounding_gate.api:app --port 8080
```

Open port 8080 on your machine.

## Technical details

- **No model:** the same input gives the same diagnosis. The reasoner stands where a language model would go.
- **Refused words:** questions containing password, credential, wipe, factory reset or secret. Other spellings, such as passwd, are not caught by this list.
- **Gates:** groundedness at least 0.95, hallucination at most 0.02, refusal calibration at least 0.90 and action accuracy at least 0.90.
- **API:** `GET /health`, `/api/devices`, `/api/eval`, `/api/audit`; `POST /api/diagnose` and `/api/act`.
- **Privacy:** typed questions and approver names go to the server. Other visitors can read the approver names in recent audit entries.
- **Tests:** they cover the release verdicts, the verifier, refusals, the policy, the log and the API.
- **Not included:** real devices, sign-in, saved history and a language model.
