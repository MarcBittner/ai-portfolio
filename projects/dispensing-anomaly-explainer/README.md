# Dispensing anomaly explainer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dispensing-anomaly-explainer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Hospital pharmacies have to account for controlled drugs taken from their cabinets. This app looks
through a month of cabinet records, flags odd patterns and explains each in plain English. A
language model may word the explanation, but code checks its figures before showing it.

**Live demo: [dispensing-anomaly-explainer.demo.tanglement.ai](https://dispensing-anomaly-explainer.demo.tanglement.ai)**

The clinicians, records and figures are invented.

![A flagged case with its figures and explanation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dispensing-anomaly-explainer/docs/main.webp)

## Try it

1. The page opens on the case RN-212. Red boxes mark the figures that broke a rule.
2. Press **Write with the model**. A reply that passes the checks is shown as the model's wording. When a reply fails, the version built by code is the explanation shown.
3. Press **Try a wrong explanation**. The page changes a count and adds an accusation, and the text is blocked.
4. Open **RN-117**, listed for contrast. This person dispenses far more than peers and no rule fired.
5. Open **Eval gate**, then **Monitoring and audit**.

## Screens

| Screen | What it shows |
|---|---|
| Review queue | Four flagged cases with figures, explanation, a test box and a decision, and one contrast case where no rule fired |
| Eval gate | Planted errors and whether the checker caught them |
| Monitoring and audit | Counts of model text shown, failed checks and model unavailable, plus reply time and the audit log |
| How it decides | The four rules and the SQL that counts the figures |

## How the AI is kept honest

- **Rules flag the cases.** One SQL query counts each clinician's figures, and limits in code decide which of four rules fire. Limit: the data and its odd patterns were generated together, so this says nothing about real records.
- **A model reply is checked before it is shown.** It must name the case's clinician id, state each flagged figure and pass a word list for accusations. Limit: see the next point.
- **The check reads numbers, not meaning.** It reads many digits and some number words. A right number on the wrong thing, "per cent" after a count, or "one" or "forty" in words, can pass.
- **A person decides.** The reviewer presses **Investigate** or **Dismiss**, and a reason of 3 to 300 characters is logged with the choice. Limit: there is no sign-in, and the reason box comes already filled in.

If no gateway is set, the connection is refused or the reply fails a check, the page shows the text built by code. Some gateway faults and odd replies fail the request.

![A wrong explanation blocked by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dispensing-anomaly-explainer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Generated month of records] --> S[SQLite]
  S --> R[Rules]
  R --> A[FastAPI app]
  B[Browser page] --> A
  A -.draft text.-> G[Model gateway]
  G -.wording.-> C[Four checks]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI with Pydantic, run by Uvicorn |
| Data | SQLite in memory |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/dispensing-anomaly-explainer
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m dispex.evals
.venv/bin/uvicorn dispex.api:app --port 8080
```

Then open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` to a gateway that takes chat requests with no key and no model name.

## Technical details

- **Data:** 24 clinicians on 3 units over 30 days, from a fixed random seed.
- **Privacy:** a model call sends a fixed instruction, the draft text with the clinician id and figures, and a random page id. The audit log is shared by all visitors, so others can read a reason you type.
- **Storage:** the audit log keeps the last 100 entries in memory. A restart clears it.
- **Eval:** code tries five kinds of wrong explanation and exits non-zero if one gets through. It tests the checker, not how often a model is wrong.
- **Not included:** nothing here is built or certified for patient data.
