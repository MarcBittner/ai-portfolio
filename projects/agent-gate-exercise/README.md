# Agent gate exercise

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-gate-exercise.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A hands-on exercise for a workshop on building software with coding agents. An agent has
proposed 14 changes to a ticket booking service. The learner sets the rules of a gate that
must stop the 8 bad changes and let the 6 good ones through.

**Live demo: [agent-gate-exercise.demo.tanglement.ai](https://agent-gate-exercise.demo.tanglement.ai)**

The service, the changes and the learners are all made up.

## Try it

1. Press **Take the tour**, or go straight on.
2. Press **Run the gate** with no rules: all 8 bad changes pass.
3. Type `migrations/` under **Protected paths** and run again. One change is now blocked, with the reason.
4. Set **Largest change allowed** to 50 and run. Good work is now blocked too.
5. Press **Fill in a worked answer**: 8 of 8 stopped, no good change blocked.

## What is on the page

| Part | What it does |
|---|---|
| Your rules | Protected paths, forbidden text, size limit, tests, acceptance criteria, known packages |
| What your gate did | Each change passed or blocked, the reason, and what a missed one would have cost |
| The room | 24 made-up learners and you: which change most let through, and whether to demo it, send a helper or move on |
| Take it back | The learner's rules written as an instruction file for a coding agent |

## Limits

- The gate reads recorded facts about each change. It runs no code.
- Text rules match plain text, so `skip` also matches a harmless variable name. That is part of the exercise.
- Nothing is stored: every run is worked out from the rules sent with it.

## Run it

```bash
pip install -e ".[dev]"
uvicorn gatelab.api:app --reload
pytest
```
