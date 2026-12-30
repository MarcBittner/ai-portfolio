# Platform deal desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-deal-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

A working sheet for partnerships between a game and social platforms: what each deal is worth, what the
platform will not allow, which deal needs attention today, and whether the last one delivered.

**Live demo: [platform-deal-desk.demo.tanglement.ai](https://platform-deal-desk.demo.tanglement.ai)**

The game, the platforms, their policies, the people and every number are made up.

## What a visitor can do

- See the pipeline with the deals that have the most open problems first.
- Change a deal's terms and see cost per retained player, the highest fee worth paying and the half-the-clicks case.
- Tick what the activation does and see what that platform blocks or puts conditions on.
- Write the brief for marketing, community and product. It is refused while something is blocked.
- Compare a finished campaign with what was promised, with the make-good owed.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn dealdesk.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. No database: the server keeps no visitor state. No language model.
- Retained players = impressions x click rate x install rate x incremental share x day-30 retention.
- Make-good is the fee times the share of guaranteed impressions not delivered.
- The assumptions are typed in; the sheet does not predict them.
