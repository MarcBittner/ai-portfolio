# Azure platform control scorecard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://azure-platform-control-scorecard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

One engineer running a lender's Azure platform has to answer for availability, recovery,
privileged access, overdue findings, code coverage and tagging. This app puts the six on one
screen, lists what is missing, gives the fix and writes an evidence file.

**Live demo: [azure-platform-control-scorecard.demo.tanglement.ai](https://azure-platform-control-scorecard.demo.tanglement.ai)**

The sample company and all its data are made up.

## Try it

1. Press **Take the tour**.
2. Tap a red card, open **Show the fix**, apply it to the sample.
3. Download the evidence file.
4. Paste your own `az resource list -o json` (and, if you like, role assignments and the resource
   IDs in Terraform state) to score tags, standing access and code coverage. Nothing is stored.

## Limits

- Availability, recovery, findings and cost use the sample only; pasted output covers tags, access and code coverage.
- Role assignments listed by `az` are the ones in force at that moment, so a role activated through PIM also shows.
- Control references are a starting map, to be confirmed with an auditor. Cost figures are rough.

## Run it

    pip install -e ".[dev]" && ruff check src tests && pytest -q
    PYTHONPATH=src uvicorn scorecard.api:app --port 8080
