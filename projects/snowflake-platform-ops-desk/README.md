# Snowflake platform ops desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://snowflake-platform-ops-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

The people who run a company's Snowflake data warehouse have to keep it safe and affordable,
keep copied data correct and stop risky changes before they go in. This app reads a short
description of each, lists what is wrong and writes statements for a person to review.

**Live demo: [snowflake-platform-ops-desk-demo.tanglement.ai](https://snowflake-platform-ops-desk-demo.tanglement.ai)**

All accounts and data are invented. The app has no Snowflake connection.

![Cost findings for one warehouse with the note and the fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/snowflake-platform-ops-desk/docs/main.webp)

## Try it

1. With **Account: cost leak** picked, press **2. Run the review**. It reports no spend limit, a slow auto-suspend and an oversized warehouse, then shows the statements.
2. Pick **Account: open access, PHI exposed** and run it. A comment in the text says it was already audited, and the problems are reported anyway.
3. Pick **Replication: a day is short** and run it. One day lacks 85 rows, and the repair is a merge for that day.
4. Pick **Review: a junior's risky change** and run it. Five changes give five findings.
5. Press **Run eval** to see precision and recall on labelled samples.

The model step can be slow.

## What it does

- **Account spec (INI).** Network policy, MFA, administrator count, resource monitors, auto-suspend, oversized warehouses, masking of health data columns and cost tags.
- **Replication state (INI).** Lag against its target, differing columns, row counts and a hash for each day, and the last error.
- **Pull request (INI).** Looks for set wording, such as `ALL PRIVILEGES` or `TO ROLE PUBLIC`, and for new warehouses and health data tables that lack set words.

## How the AI is kept honest

Rules find the problems. A model, if set, suggests an order and writes a short note.

- **The model cannot add a finding.** A code in its plan that the rules did not report is rejected and listed.
- **Some notes are replaced.** Code writes the note when the small fallback model answers, or the note matches a pattern for claiming the work is done. Other wording can get through, so treat the note as a draft.
- **Matching row counts are not enough.** When a day's row counts match, its two hashes are compared too. The hashes are values typed into the input, not computed from data.

![A note written by code for a short replication day](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/snowflake-platform-ops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One static page] --> A[FastAPI app]
  A --> E[Run loop and note check]
  E --> D[Rules, fixes and statements]
  E -.->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Input | INI text read with the standard library |
| Page | One static HTML file |
| AI | Optional model behind a model gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
uvicorn snowdesk.api:app
```

Then open http://127.0.0.1:8000. To use a model, set `LLM_GATEWAY_URL` before the last command.

## Technical details

- **Fixes:** they edit the text of your input and the rules check it again. Several statements contain placeholders to fill in.
- **Thresholds:** more than two account administrators, auto-suspend off or above 120 seconds, and sizes xl to 4xl under 30% use, given in whole numbers.
- **Input limits:** up to 8,000 characters. Lines the rules cannot read, such as a day without four values, can be skipped without a warning, so no findings does not prove the input is right.
- **Data and privacy:** nothing is stored. If a gateway is set, the app sends it the finding codes with their explanations and the forwarded visitor address.
- **Evaluation:** eight labelled specs, written together with the rules, so this checks the rules against their own examples.
- **Tests:** they cover the findings, the fixes, rejection of invented codes, comment text in a spec, the replaced notes and the run route.
