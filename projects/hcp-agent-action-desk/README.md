# What may the agent do with a doctor?

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A drug company wants an AI agent to help its field team. Before the agent sends material, books a
visit, orders samples or answers a doctor, rules decide: the agent does it, a person takes it, or
it stops. Switch a rule off and twelve situations show what goes wrong. The result downloads as a
design sheet that names how each control would be built on a CRM platform.

**Live demo: [hcp-agent-action-desk.demo.tanglement.ai](https://hcp-agent-action-desk.demo.tanglement.ai)**

All doctors, hospitals and records are invented. Nothing is sent. The rules are a sample design,
not legal advice.

## Limits

- Side effects and off-label questions are found by word lists, which miss other wordings.
- No CRM platform is connected; the build notes are a design, not running configuration.

## Run

```bash
pip install -e ".[dev]" && pytest -q && ruff check .
uvicorn desk.api:app --port 8080
```
