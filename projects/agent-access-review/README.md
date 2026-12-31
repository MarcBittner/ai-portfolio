# What can your coding agent do without asking?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-access-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding agent has a shell, files and outside tools. This app reads its permission
settings, MCP server list and a skill file, says what could go wrong, and gives a policy
to stop it.

**Live demo: [agent-access-review.demo.tanglement.ai](https://agent-access-review.demo.tanglement.ai)**

- Findings mapped to OWASP Top 10 for LLM Applications (2025) and MITRE ATLAS.
- One action tried two ways: with the pasted settings, and with the policy.
- A Cedar policy and a plan by urgency to copy.

## Run

```
pip install -e ".[dev]" && pytest -q
PYTHONPATH=src uvicorn agentaccess.api:app --port 8080
```

## Limits

- **Method:** fixed pattern checks on configuration. Nothing is run, and no model is called.
- **Settings:** the allow, ask and deny matching is a simplified model of the agent's own.
- **Cedar:** the app evaluates its own rule list; the Cedar text has not been run through the Cedar engine.
- **Data:** the examples are made up.
