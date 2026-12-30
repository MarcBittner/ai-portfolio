# Fund content release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fund-content-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

A marketing draft about an investment fund goes out only after code has checked every figure
against the approved fact sheet and a named person has approved that exact text.

**Live demo: [fund-content-release-desk.demo.tanglement.ai](https://fund-content-release-desk.demo.tanglement.ai)**

The funds, contacts and figures are made up.

## What a visitor can do

- Fix a held draft, approve it under a name and send it (simulated) to the contacts who agreed to hear about it.
- Change the text after approval and see the send refused.
- Score the checks on 18 hand-labelled drafts, first release against second, with the case still missed.
- Work out whether the next workflow pays back, or should be turned down.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn release_desk.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. No database: the server keeps no visitor state.
- The drafts are written in advance to read like an assistant's output. No language model is called.
- An approval is an HMAC over fund, approver and text, so it dies with any edit and with a restart.
- The approver's name is typed, not signed in. Nothing is emailed and no CRM is connected.
