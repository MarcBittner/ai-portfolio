# Pilot to habit: from a team's process to a workflow they keep using

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://team-pilot-to-habit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Choose who does each step of a team's process (a person, a fixed rule, an agent, or an agent with
approval), replay past cases, and launch only when the design does no harm and saves enough time.
Then see who still uses it after four weeks and carry the design to another team.

**Live demo: [team-pilot-to-habit.demo.tanglement.ai](https://team-pilot-to-habit.demo.tanglement.ai)**

All companies, people and numbers are invented.

## Try it

Press **Guided tour**. It walks an invoice process from a design that is refused to one that launches.

## What it does

| Part | What it does |
|---|---|
| Design | Who does each step of three processes: sales, finance, operations |
| Replay | Each past case with its path, wrong actions, hand-offs and hours saved |
| Launch check | Refused on any wrong action or under 40% time saved |
| Your own case | Typed text is checked for missing facts, over-limit amounts and unreadable wording |
| After launch | Recurring use by person, hours at last week's use, next step for each |
| Template | The design is saved by kind of step and applied to another process |

## What is real

No mail, CRM or accounting system is connected. In the replay the agent is a fixed stand-in that
reads anything and questions nothing, so the guards around it decide the outcome. Your own case is
read by rules, plus a small language model when you tick the box (`LLM_GATEWAY_URL`); the model can
add a stop and cannot remove one. Usage figures after launch are invented.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/team-pilot-to-habit
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn teampilot.app:app --port 8080
```
