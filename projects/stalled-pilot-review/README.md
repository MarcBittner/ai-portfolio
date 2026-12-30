# Stalled pilot review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stalled-pilot-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

For an AI pilot that worked in a demo and never went live: what blocks production, what to build,
what it is worth each month, and a one-page note for the sponsor.

**Live demo: [stalled-pilot-review.demo.tanglement.ai](https://stalled-pilot-review.demo.tanglement.ai)**

The pilots, companies and numbers are made up.

## What a visitor can do

- Take a guided tour of three stalled pilots: one to fix, one to release, one to stop.
- Change what is known and see the verdict, the gates and the monthly value follow.
- Get a design (rules, retrieval or one checked model call, with approval for any write) named for
  Azure AI, AWS Bedrock or Google Vertex AI.
- See the repairs in order of dependency and copy the sponsor note.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn pilotreview.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. No database: the server keeps no visitor state. No language model.
- Quality passes only when the lower end of the 95 % Wilson interval on the test set reaches the target.
- Advice is to stop when the monthly value is not positive or repairs take more than 18 months to pay back.
- Token prices and the weekly repair cost are assumptions shown on the page.
