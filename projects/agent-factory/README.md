# agent-factory

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![agent-factory](docs/screenshot.png)

Build a configurable tool-using agent from a declarative spec, then run it. The deterministic core runs fully offline; a free model only sharpens planning and the final answer.

**Live:** https://agent-factory-zar2.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and pick a template.
2. Ask a question and read the run trace (plan, tool calls, observations).
3. Edit the spec (tools, planner, step budget, guardrails) and re-run.

## Architecture

- **Spec is the agent:** a validated Pydantic `AgentSpec` drives planning, tools and guardrails.
- **Python 3.11 + FastAPI** service with a static single-page UI.
- Deterministic rule planner over safe offline tools; optional model routing (free by default).
- Orchestration layer and a scaffold command that emits a standalone agent.

## Run locally

```bash
cd projects/agent-factory
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8017
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
