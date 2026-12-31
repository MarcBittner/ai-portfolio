# River release gates

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://river-release-gates.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A release of a river gauge service goes through gates before a change control board sees it: no
medium or high lint finding, at least 80 % statement coverage, a sandbox that runs on canned data
with no credential and no live feed, a dependency scan, a container image scan and a checked
Terraform configuration.

**Live demo: [river-release-gates.demo.tanglement.ai](https://river-release-gates.demo.tanglement.ai)**

All gauges, levels and rainfall figures are made up.

## Try it

Press **Take the tour**, or tick a fault, press **Run the gates**, take the repair and download the
release paper.

## What runs and what does not

| Part | How |
|---|---|
| Ruff, tests with coverage, outbound calls refused, credential search, dependency match | Run for each visitor on a private copy of `sample/` |
| Trivy image reports, `terraform validate`, `trivy config` | Made beforehand, committed in `reports/`, shown with their date |
| `pipelines/.gitlab-ci.yml`, `pipelines/github-actions-release.yml`, the AWS deploy steps | Written for the project, not run here |
| `infra/` (ECS Fargate, Aurora PostgreSQL, Lambda) | Validated and scanned, never applied |

The visitor picks faults from a fixed list; nothing typed by a visitor is run.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
python -m gatedesk.gates all        # exit 1 when a gate stops the release
uvicorn gatedesk.app:app --app-dir src --port 8080
```
