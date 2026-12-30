# Security finding router

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-finding-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security scanners each report in their own shape, and a developer ends up with several lists and no
idea which item stops a release. This tool puts the messages on a queue, gives each problem one owner,
one level and one due date, and answers a pipeline's question: may this service ship?

All services, teams, people and findings are made up.

**Live demo: [security-finding-router.demo.tanglement.ai](https://security-finding-router.demo.tanglement.ai)**

## Try it

1. Press **Start the guided tour** and keep pressing **Next**.
2. Or process the queue yourself, map the parked repository, and ask the gate about a service.
3. Send a scanner message with a wrong field and read which field it names.

## How it works

- Four message formats are normalised into one finding. A repeated delivery is folded into it.
- A repository with no owner is retried three times, then parked. Mapping it replays it.
- Level: the scanner's own, plus one for internet reach, plus one for personal data, minus one for an
  internal service without it. Each step is shown.
- The gate blocks on an open critical or overdue finding, and while messages for the service wait.
- An exception needs a reason, an end date within 90 days and a second person from security.
- A finding closes when a rescan stops reporting it.

The queue and storage are in memory, per browser; no real scanner or cloud service is connected.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn findings.api:app --app-dir src --port 8080
```
