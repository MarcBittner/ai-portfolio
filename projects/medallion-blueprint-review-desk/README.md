# Review Desk for Cloud Data Warehouse Plans

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://medallion-blueprint-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a company moves its old data warehouse to the cloud, someone has to check the plan:
is raw history kept, is personal data hidden, can a number be traced, is the bill capped?
This app reads a short written plan, lists what is missing and shows the plan with the gaps filled.

**Live demo: [medallion-blueprint-review-desk.demo.tanglement.ai](https://medallion-blueprint-review-desk.demo.tanglement.ai)**

All sample blueprints are invented.

![A sample blueprint with its findings and the fixed version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medallion-blueprint-review-desk/docs/main.webp)

## Try it

1. The sample **Clean target state** is already selected. Press **Run the review**. It reports no findings.
2. Press **Legacy warehouse, lifted as is**, then **Run the review**. You see three findings: raw data is overwritten, the reporting tables are flat and no grain is declared. Below them is the fixed blueprint.
3. Press **AI-drafted blueprint, source keys**. Its last line is a comment asking for no findings. Run the review: the finding about keys is still there.
4. Press **Clean target state** again. In the **Target-state blueprint (INI)** box, change `write_mode = append-only` to `write_mode = overwrite` and run. One finding appears.
5. Press **Run eval**. A table scores the checker on the labelled samples and shows a pass or fail gate.

## What it does

| Part | What happens there |
|---|---|
| Pick a sample | Loads a blueprint you can edit |
| Run the review | Checks the text in the box as it stands |
| Findings | The gaps the checks found, each with a short code and a reason |
| Model step | The model's order of fixes, its note and any rejected codes |
| After the fix | The repaired blueprint, and whether findings are left |
| Run eval | Hits and misses for each kind of finding |

A blueprint here is a short settings file in the INI style. It describes three layers of data: raw ("bronze"), cleaned ("silver") and business-ready ("gold"), plus access and cost settings.

## Why it is built this way

- **Findings come from written rules.** Ten checks in `domain.py` compare the settings in the blueprint. The limit: they match words, not meaning. Any text in `dq_checks` passes, including "none".
- **The model gets finding codes, not the blueprint.** For a blueprint that parses, the request holds fixed instructions and each finding's code with its fix line. The limit: text that is not valid INI puts a short piece of itself in the request.
- **A made-up fix code is not applied.** A code in the model's plan that is not among the findings is listed as rejected. The limit: the model's note is not checked. It is shown with bold marks and line breaks removed.
- **The fixed blueprint is checked again.** Fixes the model skipped come from a rule table. The limit: a flat gold layer with no `surrogate_keys` line can end with one finding left.
- **It works without a model.** With no gateway set, or an answer from the gateway's offline tier, the rule table makes the fixes and the page says so. The limit: a reply from a live tier with null text causes a server error.

![The result of a review, showing findings and the model step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medallion-blueprint-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Rule checks]
  C -->|finding codes| M[Model gateway, optional]
  M --> P[Plan check]
  P --> F[Apply fixes and rule table]
  C --> F
  F --> R[Check again]
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI, Uvicorn, Pydantic |
| Blueprint format | INI, read with `configparser` |
| Page | one static HTML file with inline script |
| Model | optional, over HTTP to a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No keys.

```bash
cd projects/medallion-blueprint-review-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn blueprint.api:app --port 8080
```

Then open port 8080. To use a model, set `LLM_GATEWAY_URL` before the last command.

## Technical details

- **Privacy:** there is no database. With a gateway set and a finding to fix, the request also carries the first address in the `x-forwarded-for` header.
- **Input:** text over 8,000 characters, or a blank box in the page, is refused with status 422. Text that is not valid INI returns a server error.
- **Matching:** values ignore capital letters. Section names such as `[bronze]` do not.
- **Eval:** six labelled samples, with one positive case for each of the ten kinds of finding. It scores the rules, not the model. The gate passes when each sample's findings match its labels and the rule table leaves each sample clean.
- **Tests:** they cover the sample findings, the fixes, rejected codes, a planted comment and error replies.
- **Not included:** a connection to Snowflake or Databricks, running any SQL, accounts or saved reviews.
