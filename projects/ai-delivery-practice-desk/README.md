# AI delivery practice desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-delivery-practice-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When each team uses AI coding assistants its own way, results depend on who leads the team.
This app keeps one written standard, shows which teams have drifted from it, checks work at
each step, scores new tools the same way and reports adoption and cost per project.

**Live demo: [ai-delivery-practice-desk.demo.tanglement.ai](https://ai-delivery-practice-desk.demo.tanglement.ai)**

All teams, projects and figures are invented.

![Teams and how far each follows the standard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-delivery-practice-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. On **Team standards**, one of five teams is on the standard, and the file of Fan Mobile App shows three gaps.
2. Press **Generate from standard**. The panel shows **No gaps** and the top tile becomes 2 of 5.
3. Open **Work gates** and press **Check gate and advance** on the card W-101. It is blocked. Add two lines to its spec, starting `AC1:` and `AC2:`, and press it again. It moves to plan.
4. Open **Tool trials**. Set **Works with any assistant** to 90 and press **Recalculate decisions**. The test generator goes from Hold to Drop.
5. Open **Project report**, press **Report APP**, then **Draft status report**. Type a name in **Approved by** and press **Approve report**.

## Screens

| Screen | What it does |
|---|---|
| Team standards | Each team's instruction file, its gaps, and the rules, which can be edited and published |
| Work gates | Work items moving from spec to plan, build, review and released |
| Tool trials | Tools on trial, with a weighted score and an adopt, hold or drop decision |
| Project report | Adoption, cost, delivery and risks per project, with a status report to approve |

## Why it is built this way

- **One standard writes each assistant's file.** The same rules produce the instruction file for Claude Code, GitHub Copilot, Codex and Atlassian Rovo, each with the rules that apply to it. The files are kept in the app, not read from repositories.
- **Drift is named rule by rule.** Each required rule can show as missing, outdated or altered. A hyphen line not written as a rule is listed as a local instruction. Text without a hyphen, a higher version number, an earlier line with a repeated id and a rule line with an id the team does not need all pass unseen.
- **A work item moves when its gate passes.** The gates ask for acceptance criteria, a named plan approver, tests and token spend within budget, and a reviewer other than the author. Names and test counts are typed in, and nothing confirms them.
- **A failed hard gate cannot be outscored.** A tool that fails one is dropped at any weights. Adopting also needs 20 trial tasks and a score that rounds to 70 or more.

![Work items and the checks each one still fails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-delivery-practice-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Standard: render and compare]
  A --> G[Stage gates]
  A --> T[Tool decisions]
  A --> R[Forecast, risks and draft]
  S --> D[(Data in memory)]
  G --> D
  R --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | In memory, no database and no language model |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/uvicorn practicedesk.api:app --port 8000
```

The API is listed at `/docs`.

## Technical details

- **Forecast:** items left divided by the mean, best and worst weekly throughput of the last six weeks.
- **Risks:** a likely or slow-run finish past the date, token cost over budget, fewer than 60% of developers active, or more escaped defects.
- **Report:** the forecast and delivery lines name their source board and the cost line names the project code. The risk lines name no source. The draft can be rewritten before approval, and the approver is just a typed name.
- **Data:** it lives in memory, resets on restart and is shared by everyone who opens the page.
- **Not included:** sign-in, reading real repositories, links to assistants or trackers, and calls to a language model.
