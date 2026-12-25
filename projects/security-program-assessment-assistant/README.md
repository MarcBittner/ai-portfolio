# Security program assessment assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-program-assessment-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company answering a security questionnaire often believes more is in place than its
setup shows. This app compares the answers with the infrastructure config, scores both, and
turns the gaps into a dated plan with an owner for each.

**Live demo: [security-program-assessment-assistant.demo.tanglement.ai](https://security-program-assessment-assistant.demo.tanglement.ai)**

The sample customer and its config are invented.

![Claimed and evidenced scores with the disagreements listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-program-assessment-assistant/docs/main.webp)

## Try it

1. Press **Run assessment**. Each framework shows an audit-ready score and the score as the customer described it.
2. Read the list headed "Said yes, config says no", then click a configuration finding for its file, line, fix and a plain explanation.
3. Open **3 Program**. Type "trust me" as evidence on one row and press **Mark done**. It gets no audit-ready credit.
4. Open **4 Founder summary** and press **Write the summary**. The page says which tier answered. This can take a minute.
5. Open **1 Intake** and press **Try a framework with no mapping**. The app refuses instead of making one up.

## Screens

| Screen | What it does |
|---|---|
| Intake | The sample answers and config, ready to edit and run |
| Posture | Claimed and audit-ready scores, disagreements, findings and controls |
| Program | Open controls with owner, due date, phase, action and an evidence box |
| Founder summary | A short summary for a non-technical reader |
| Eval | Scanner results on two labelled bundles, plan checks and wording checks |

## How the AI is kept honest

- **Code does the assessment.** Scores, priority and due dates are computed without a model. The limit: the scanner has 13 rules and is not a full review.
- **The model text is screened.** A draft that fails a check for new digits and unknown control ids is replaced or withheld. The limit: the check is narrow, so a small figure before a full stop, ids of another shape, numbers in words and figures on the wrong subject can pass.
- **Audit-ready needs something shown.** It takes an https link on a row marked done, or a yes answer on a control the scan covers and finds clean. The limit: the link is not opened, and any non-empty config counts as scanned.
- **An unknown framework is refused.** The five mapped ones are SOC 2, ISO 27001, HIPAA, NIST CSF and CMMC. The limit: the mapping is a planning crosswalk, not the standards' text.

![The program with owners, due dates and evidence boxes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-program-assessment-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  A --> S[Config scan]
  A --> L[Scoring and schedule]
  S --> L
  A -->|optional| M[Model gateway]
  M --> C[Wording check]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, pydantic, uvicorn, PyYAML |
| Page | One static HTML file |
| State | Held in the page and sent with each request |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-program-assessment-assistant
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m spa.evaluation
uvicorn spa.api:app --port 8000
```

Then open http://localhost:8000 in a browser. Without `LLM_GATEWAY_URL` the built-in wording is shown.

## Technical details

- **Catalog:** 27 controls, each with a risk, effort, owner role, dependencies, question and framework references.
- **Scan:** Terraform resource blocks and Kubernetes manifests: storage encryption and public access, open admin ports, database settings, wildcard access rules, key rotation, audit trail, container privileges, image pinning, secrets and network policy.
- **Claimed score:** yes counts 1, partial half, no nothing, and an answer the scan contradicts is halved. A row marked done counts in full.
- **Marking done:** the row leaves the plan even when its link is rejected.
- **Priority:** risk times the number of chosen frameworks that use the control, divided by the square root of remaining effort, raised by half for a contradiction. Work is scheduled around each owner's weekly capacity and dependencies.
- **Eval limit:** the same author wrote the rules and the labels, so it only catches regressions.
- **Privacy:** the server keeps no intake. With a gateway set, summary facts or a finding's evidence line are sent to it with a visitor address.
- **Not included:** sign-in, cloud connectors, or a database.
