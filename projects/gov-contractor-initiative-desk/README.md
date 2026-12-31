# Government contractor initiative desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gov-contractor-initiative-desk.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A government contractor wants AI and automation, and also handles controlled unclassified
information (CUI). This app screens each idea, funds what passes within a budget and checks
the results afterwards.

**Live demo: [gov-contractor-initiative-desk.demo.tanglement.ai](https://gov-contractor-initiative-desk.demo.tanglement.ai)**

All ideas and figures are invented. The screen is a simplified one, not a CMMC assessment.

## What it does

- Blocks an idea that would process CUI outside the protected enclave, until it is moved there.
- Holds an idea that lacks multi-factor sign-in or an audit log for CUI, or a person who checks the output.
- Funds what passes, best first-year return first, within the budget.
- Compares hours really saved with hours promised; under 70% says stop or fix.
- Writes a short brief to copy.

Nothing is stored on the server; the page holds your changes and a reload clears them.

## Run it

```
pip install -e ".[dev]"
uvicorn initdesk.api:app --port 8080
pytest
```
