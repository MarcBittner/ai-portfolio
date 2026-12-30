# School-hours error budget

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://school-hours-error-budget-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)

A web filter for schools can meet 99.9% uptime and still fail a whole lesson. This app counts
the error budget in each region's school hours, shows which outages would page someone and how
soon, drafts the incident update and writes the alert policies as Terraform.

**Live demo: [school-hours-error-budget-demo.tanglement.dev](https://school-hours-error-budget-demo.tanglement.dev)**

All traffic, regions and incidents are made up.

## Try it

1. Press **London lesson time**: a 30 minute fault spends 27.8% of an all-day budget and 119% of the school-hours one.
2. Press **Same outage at night**: no page.
3. Press **Filter lets pages through**: it pages on a Saturday.
4. Copy the Terraform.

## Rules

- Target 99.9%. School day 08:00 to 16:00 local, Monday to Friday, 21 days a month.
- Page when the burn rate is over 14.4 (1 hour and 5 minute windows) or over 6 (6 hour and 30 minute windows), after the Google SRE Workbook, chapter 5.
- The same thresholds: faults that stop pages loading page only in school hours, faults that let blocked pages through page at any hour.

## Limits

- Traffic is taken as even within the school day. Fixed time offsets: no daylight saving, no holidays.
- The page time counts no scrape or delivery delay.
- The Terraform covers faults that stop pages loading. It has not been applied to a cloud project.

## Run it

```
pip install -e '.[dev]'
pytest
uvicorn schoolhours.api:app --port 8080
```
