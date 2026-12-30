# Outage drill coach

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://outage-drill-coach.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A practice incident for someone learning reliability work: take the page, choose what to check, pick a cause and a first
action, write it up, and get feedback on how you worked.

**Live demo: [outage-drill-coach.demo.tanglement.ai](https://outage-drill-coach.demo.tanglement.ai)**

All services, numbers and incidents are made up.

## Try it

1. Press **Guided tour**, or pick an incident.
2. Run checks. Each costs minutes, and the order counts.
3. Choose a cause and a first action, write two lines, and press **Get coach feedback**.
4. After a drill or more, press **Write session notes** for the agenda of the next coaching session.

## How it works

- `scenarios.py`: three incidents, what each check shows, and which checks carry the diagnosis.
- `coach.py`: five habits (impact, evidence, cause, safe action, write-up), the error budget burn rate, and the session notes.
- `api.py`: FastAPI. Nothing is stored; the browser keeps your attempts until you reload.

The feedback is rule based. In the write-up it looks for words that name the evidence and a concrete change; it does not
judge the writing, and a human coach should read it.

## Run it

```bash
pip install -e '.[dev]'
pytest && ruff check .
uvicorn drill.api:app --port 8080
```
