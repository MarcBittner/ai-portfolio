# Control period desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://control-period-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A SOC 2 Type 2 audit asks whether each control worked through a whole period, not on one day.
This tool tests twelve controls over six months of a sample company's records (staff and leavers,
AWS and GCP access, pull requests, findings, audit logging, vendors, policies, an incident
exercise). A failure stays on the period's record after it is fixed.

**Live demo: [control-period-desk.demo.tanglement.ai](https://control-period-desk.demo.tanglement.ai)**

All data is made up. It gives no audit opinion.

## Try it

1. Press **Start guided tour**, or open a control.
2. Open an exception to see the rows that caused it.
3. Give it an owner and a date, or accept the risk with a reason and an end date.
4. Press the fix button, then **Run the test again**. The control passes today; the exception stays.
5. Under **Engineer friction**, read how long security reviews and exception requests took.
6. Under **Downloads**, take the evidence pack and the one-page board summary.

## Control mapping

Criterion numbers are from the AICPA 2017 Trust Services Criteria; Annex A numbers from ISO/IEC 27001:2022.
The mapping is one reasonable choice, not an auditor's.

| Control | SOC 2 | ISO 27001:2022 |
|---|---|---|
| IAM-01 leavers removed within a day | CC6.2, CC6.3 | A.5.18, A.6.5 |
| IAM-02 access keys replaced within 90 days | CC6.1 | A.5.17 |
| IAM-03 second factor on console sign-in | CC6.1 | A.8.5 |
| IAM-04 administrator rights only for approved people | CC6.3 | A.8.2 |
| CHG-01 independent approval of every merge | CC8.1 | A.8.32 |
| CHG-02 security checks pass before merge | CC8.1 | A.8.29 |
| VUL-01 findings fixed in time | CC7.1 | A.8.8 |
| LOG-01 audit logging stays on | CC7.2 | A.8.15 |
| VEN-01 yearly vendor review | CC9.2 | A.5.22 |
| POL-01 yearly policy approval | CC5.3 | A.5.1 |
| POL-02 joiners acknowledge the policy | CC2.2 | A.6.3 |
| IR-01 incident exercise and follow-ups | CC7.4 | A.5.24 |

Numbers checked against: [criteria text](https://github.com/intuitem/ciso-assistant-community/blob/main/backend/library/libraries/soc2-2017.yaml),
[Annex A list](https://www.isms.online/iso-27001/annex-a-2022/).

## Rules

| Rule | Where |
|---|---|
| A test run adds or closes exceptions and never deletes one | `src/app/controls.py` `run` |
| A fix changes the company data only; the next run reads it | `src/app/controls.py` `fix` |
| Each visitor has a separate database | `src/app/main.py` `visitor` |
| Cells that a spreadsheet would read as a formula are quoted | `src/app/report.py` `cell` |

## Run

```
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn app.main:app
```
