# What should the service agent do in its first release?

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service business wants an AI agent for its calls and chats. Correct the discovery answers for each
contact reason and the design follows: agent, agent with a person deciding, or a person; the
conversation flow; the agent's instructions; twelve release tests with guardrails you can switch off;
the value at your assumptions and a roadmap. It downloads as one design sheet with Mermaid flows.

**Live demo: [service-agent-blueprint.demo.tanglement.ai](https://service-agent-blueprint.demo.tanglement.ai)**

The company, volumes and customers are invented. Nothing is stored or sent.

## Limits

- No AI model is called: written rules and word lists stand in for the agent and miss other wordings.
- No CRM or telephony platform is connected; the instructions are a design, not running configuration.

## Run

```bash
pip install -e ".[dev]" && pytest -q && ruff check .
uvicorn blueprint.api:app --port 8080
```
