# AI coaching workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-coach-workflow-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A team has Copilot, ChatGPT, Claude or Gemini and does not know which parts of its work to give it.
This tool takes one weekly task and produces what a hands-on coaching session needs.

**Live demo: [ai-coach-workflow-bench.demo.tanglement.ai](https://ai-coach-workflow-bench.demo.tanglement.ai)**

The teams and tasks are made up.

## Try it

1. Press **Take the tour**, or pick a team and edit its steps.
2. **Map** marks each step: an agent can run it, the assistant drafts and a person checks, a person approves, or a person does it.
3. **Assistant** writes instructions for the chosen tool and three tests to run first.
4. **Prompt** checks a learner's prompt for task, reader, source material, shape and what to do when unsure.
5. **Session** lays out an hour around the team's own steps.

## How it works

Fixed word rules in Python (`src/coachbench/coach.py`). No model is called, so the same input gives the same
answer. The rules read action words only: a step worded unusually can be marked wrong, and the sensitive-data
check finds only obvious words and patterns. Nothing typed is stored.

## Run it

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn coachbench.api:app --port 8080
```
