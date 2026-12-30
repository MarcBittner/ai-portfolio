# Will a lab result get lost when a clinic goes live?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinic-golive-result-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

Before a clinic switches on a result inbox, the engineer replays a sample day of the clinic's
lab messages (HL7 v2), sees which results would be stuck, missed or shown twice, changes the
site setup until none are, and copies a go-live note. A second panel routes one message the
visitor types.

**Live demo: [clinic-golive-result-check-demo.tanglement.dev](https://clinic-golive-result-check-demo.tanglement.dev)**

![The verdict and the setup changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-golive-result-check/docs/screenshot.png)

The clinic, clinicians, patients and results are invented. The ranges are examples, not
medical advice. No model is used and nothing a visitor types is stored.

## Stack

Python and FastAPI, SQLite for the lookups, React and TypeScript for the page.

## Run it

```
cd web && npm ci && npm run build && cd ..
pip install -e .
WEB_DIST=web/dist uvicorn golivecheck.api:app --port 8080
```

## Test it

```
pip install -e '.[dev]' && pytest
cd web && npm test && npm run typecheck
```
