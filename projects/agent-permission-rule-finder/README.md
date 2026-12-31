# Is your coding agent allowed to do that?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-permission-rule-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team wants its AI coding agent (a tool that writes code and runs commands) to do something. Is it allowed, and which rule says so? The page answers that for rules set on four levels, and makes the settings file that has the same effect in Claude Code.

**Live demo: [agent-permission-rule-finder-demo.tanglement.dev](https://agent-permission-rule-finder-demo.tanglement.dev)**

The company, teams, rules and requests are made up.

![A request with its answer, the four levels of rules and the settings file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-permission-rule-finder/docs/screenshot.png)

## Try it

1. Under **What the agent wants to do** choose **Checkout team: push to main** and press **Is it allowed?**. The answer is **Stopped**, decided by the firm rule `Bash(git push * main)`. The team's own allow rule for pushing is listed as lost.
2. Press **Allow it for my team**. It stays **Stopped**, the page says why, and 0 of the 60 recorded requests change.
3. Choose **Checkout team: add a package** and press **Is it allowed?**. The answer is **Ask a person first**, decided by a team rule.
4. Press **Allow it for my team**. The answer is **Allowed**, and 8 of the 60 recorded requests of last month would now come out differently.
5. Choose **Support team: query the warehouse**, ask, then allow it. It moves from **Stopped** to **Ask a person first**, because the firm's ask rule still applies.

**Show me in 4 steps** does steps 1 to 4 for you. **Reset sample data** returns to the first visit.

## What it does

| Part | What it does |
|---|---|
| Answer and four levels | Shows the deciding rule, its reason, and every other rule that matched |
| Team lead | Loosens the team's own rule and recounts last month |
| Settings file | A `managed-settings.json` for the team, to read or download |
| Limits of Claude Code | Says what the file cannot express, such as kinds of data |

## Who runs it this way

Claude Code's [server-managed settings](https://code.claude.com/docs/en/server-managed-settings) let an organization give each group of members its own configuration (on an Enterprise plan). Those configurations do not merge, so each one must hold every rule the group needs. This is why the page makes one complete file per team. The [permissions](https://code.claude.com/docs/en/permissions) page gives the order: deny, then ask, then allow. The four named levels are this page's own idea. Claude Code has no such levels.

## Why it is built this way

- **A no from above stays a no.** All matching rules are sorted deny, ask, allow, and only then by level. A test builds 400 random rule sets and shows that no change below weakens a firm or business unit rule.
- **The team lead can touch only their own rules.** The change removes team and use case rules and adds an allow rule. It never edits the two upper levels.
- **The file follows the published schema.** All twelve files (six requests, before and after) pass a copy of it.
- **Claude Code was run with each file.** In twelve recorded runs on version 2.1.358 it gave the same answer as the page. Each record carries a fingerprint of its file, so a changed rule fails the tests until it is run again.

![The team lead's change and the settings file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-permission-rule-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[service.py: answer, change, recount]
  S --> E[engine.py: join the four levels]
  S --> D[data.py: made-up rules and requests]
  S --> R[claude_check.json: recorded runs]
  C[tests/check_with_claude.py] -. run by hand .-> R
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | Rules and requests in one Python file, no database |
| Tests | pytest, jsonschema, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-permission-rule-finder
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m rulefinder
```

Then open http://localhost:8080. To record the runs again, you need a signed-in `claude` command: `python tests/check_with_claude.py`.

## Technical details

- **Privacy:** nothing a visitor does is stored. The change lives in one request, so visitors do not affect each other.
- **Limits:** the page understands only the rule shapes in the sample rules. It does not split compound commands. No model is called.
- **Limits of the recorded runs:** the file was passed with `--settings`, not installed as managed settings, so the managed-only key had no effect there. The connectors and `npm` were stand-ins, and the web address does not exist.
- **Assumption:** each team has one use case, so one file per team is enough.
- **Left out:** sandbox settings and lists of permitted connector servers, because the question is about one permission rule.
- **Choice:** one joined file per team. Not taken: a file per level in `managed-settings.d/`, because server-managed group settings do not merge.
- **At ten times the size:** rules would move to reviewed files, and a job would build each group's file and recount real logs.
- **Personal data and legal duties:** none is held. A real request log would name people and need a retention rule.
