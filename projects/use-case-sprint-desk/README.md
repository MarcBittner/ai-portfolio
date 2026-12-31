# Use case sprint desk: from a lending team's pain point to a tested playbook

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://use-case-sprint-desk.demo.tanglement.ai)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Rank a mortgage team's tasks by monthly value, stop the unsafe ones, test a prompt against sample loan
files, check any model's answer, and write the playbook the team keeps.

**Live demo: [use-case-sprint-desk.demo.tanglement.ai](https://use-case-sprint-desk.demo.tanglement.ai)**

All borrowers, figures and saved answers are invented.

## Try it

Press **Guided tour**. It runs a first prompt that fails three test files, then a tightened one that passes.

## What it does

| Part | What it does |
|---|---|
| Pain points | Hours and dollars a month, net of checking time; add your own |
| Gate | Stop, compliance first, or run, from four facts about the task |
| Prompt lab | Two prompts for three use cases, each against sample files |
| Your model | Paste an answer from any model and see which checks fail |
| Playbook | Prompt, value, gate and test results as one Markdown file |

## What is real

No model is called: the saved answers were written by hand. The checks match words and figures, so they
miss a promise or a personal trait worded another way. They are a first filter before a person reads.
Nothing typed is stored.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/use-case-sprint-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn sprintdesk.app:app --port 8080
```
