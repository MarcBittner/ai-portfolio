# agent-sandbox

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![agent-sandbox](docs/screenshot.png)

A ReAct-style agent over a closed set of safe, deterministic tools: thought, action, observation, with results chained across steps and the full trace returned.

**Live:** https://agent-sandbox-0al5.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and ask a multi-step question.
2. Read the thought → action → observation trace.
3. Try a unit conversion or date question that chains two tools.

## Architecture

- Tools are pure and side-effect-free: calculator on a whitelisted AST walk (never `eval`), units, dates, small knowledge base.
- **Rule planner** is deterministic; an optional LLM planner proposes a JSON plan over the same registry.
- Local-first model router with deterministic fallback.
- **Python 3.11 + FastAPI**, static trace UI.

## Run locally

```bash
cd projects/agent-sandbox
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8004
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
