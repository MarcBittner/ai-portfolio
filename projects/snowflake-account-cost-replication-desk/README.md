# Snowflake account, replication and change review desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team running a Snowflake data warehouse has to keep the account safe and cheap, keep copied data
correct and stop risky changes before they merge. This app reads a short description of each
and lists what is wrong, with the statements a person would review.

This app has no live demo; run it on your own machine. All specs are invented, and no Snowflake account is contacted.

![Cost findings for one warehouse with the fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/snowflake-account-cost-replication-desk/docs/main.webp)

## Try it

Start the app with the commands under Run it and open the page.

1. With **Account: cost leak** picked, press **2. Run the review**. An oversized warehouse that idles for 900 seconds and has no spend limit is reported, with statements to fix it.
2. Pick **Account: open access, PHI exposed** and run it. A comment in the text claims the account was audited, and the problems are reported anyway.
3. Pick **Replication: a day is short** and run it. The target lacks 85 rows on one day, and the repair is a merge for that day.
4. Pick **Review: a junior's risky change** and run it. Five changes give five findings.
5. Edit a value and run again, then press **Run eval**.

## What it does

- **Account spec (INI).** Network policy, MFA, administrator count, resource monitors, auto-suspend, oversized warehouses, masking of health data columns and cost tags.
- **Replication state (INI).** Lag against its target, differing columns, row counts and a hash for each day, and the last error.
- **Pull request (INI).** Looks for set wording, such as `ALL PRIVILEGES` or `TO ROLE PUBLIC`, and for new warehouses and health data tables that lack set words.

## How the AI is kept honest

Rules find the problems. A model, if set, suggests an order and writes a short note.

- **The model cannot add a finding.** A code in its plan that the rules did not report is rejected and listed. The note's wording is not checked.
- **Matching row counts are not enough.** When a day's row counts match, its two hashes are compared too. The hashes are values typed into the input, not computed from data.
- **The result is checked again after the fixes.** The fixes change the text of your input, not a real account, and several statements contain placeholders to fill in.

![A short day repaired by a merge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/snowflake-account-cost-replication-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One static page] --> A[FastAPI app]
  A --> E[Run loop]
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

- **Thresholds:** more than two account administrators, auto-suspend off or above 120 seconds, and sizes xl to 4xl under 30% use, given in whole numbers.
- **Input limits:** up to 8,000 characters. Lines the rules cannot read, such as a day without four values, can be skipped without a warning, so no findings does not prove the input is right.
- **Data and privacy:** nothing is stored. If a gateway is set, the app sends it the finding codes with their explanations and the forwarded visitor address.
- **Evaluation:** precision and recall for each finding class on eight labelled specs. The specs and the rules were written together, so this checks the rules against their own examples.
- **Tests:** they cover the findings, the fixes, rejection of invented codes, comment text in a spec and the run route.
