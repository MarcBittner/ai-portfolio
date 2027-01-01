# A new team wants the staff assistant: what to switch on

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://assistant-team-onboarding-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team asks a hospital's AI chat assistant for more. Rights add up, so a harmless
switch can be too much for the few people who also hold another role. This page says what to switch on,
what waits for whose yes, and who could do more afterwards.

**Live demo: [assistant-team-onboarding-check.demo.tanglement.ai](https://assistant-team-onboarding-check.demo.tanglement.ai)**

The hospital, its teams, people, rules and figures are all made up.

![The surgery scheduling request turned into settings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/assistant-team-onboarding-check/docs/screenshot.png)

## Try it

1. The surgery scheduling team is chosen. Press **Turn it into settings**. The task that starts by itself is held for 3 of 14 people who may open patient files. 11 people get everything, 3 wait.
2. Set **How the setting is given** to **Change the shared role** and press the button again. Everything waits: the shared role would also reach 212 people in 5 other teams.
3. Set it to **New role, not for patient-file staff**, press the button, then press **Switch it on**. **Record of changes** shows who asked, the approval, the time and each before and after.
4. Press **Take it back**. The settings are as before.

## What it does

| Part | What it does |
|---|---|
| A team's request | Six prepared requests, read by written rules |
| How the setting is given | A new role for the team, the same without patient-file holders, or a change to the shared role |
| Settings list | One line a setting: on, waiting or off, with the reason and who must say yes |
| What would change | Each role and group, before and after, then **Switch it on** |
| Page for the team | What they can do, cannot yet and why, who to ask |
| Record of changes | Each change as text and YAML, with **Take it back** |
| Test count | 60 hand-answered requests, run live, list behind a click |

**Show me in 4 steps** walks this path. **Reset sample data** starts again.

## Who runs it this way

All five pages opened and read on 1 January 2027.

- OpenAI, [role-based access control](https://help.openai.com/en/articles/11750701-managing-feature-access-with-role-based-access-control): roles add up, a grant from any role stays even if another is off, a role on default follows the workspace setting, and Lockdown Mode is checked separately. The page's calculation follows this.
- OpenAI, [groups](https://help.openai.com/en/articles/9083985-managing-groups-and-group-managers): one person can be in several groups, and synced groups are changed in the identity system.
- OpenAI, [HIPAA eligible features](https://help.openai.com/en/articles/20001069-hipaa-eligible-products-and-functionality): features not listed are not automatically covered by the health privacy contract, and event-started tasks are named as not covered. Web search is listed as eligible, so the ban on pairing it with patient files is stricter than OpenAI's list. The page's rules are the made-up hospital's own, and the list changes.
- US rule [45 CFR 164.514(d)](https://www.law.cornell.edu/cfr/text/45/164.514): a hospital names which persons need patient information, and on what conditions.
- NIST [control CM-3](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-3/): review a change for security and privacy impact, record the decision and keep the record.

## Why it is built this way

- **Every person is recalculated.** For all 434 people, code adds the default, direct and group roles, then lockdown, before and after. Of 29 rightly held test requests, 22 showed only this way.
- **Rules are about pairs.** Patient files with web search, with a task started by a mail, or with an agent; and an agent with mailbox reading. No setting is held alone.
- **Nobody outside the asking team may gain.** A change to a shared role that reaches another team waits for the security team.
- **Synced groups are left alone.** To leave people out, the change makes a second group by hand and says someone must keep it current.
- **Taking back is narrow.** Only values still as the change left them are restored. A later change that builds on it stops the undo and is named. Only the tests reach this.

![The shared role held because it reaches other teams](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/assistant-team-onboarding-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page: app.js] --> A[api.py: FastAPI]
  Y[(YAML: hospital, requests, cases)] --> W[world.py: schema]
  W --> A
  A --> P[plan.py: try each setting]
  P --> R[rights.py: every person]
  A --> C[changes.py: switch on, take back]
  A --> N[count.py: 60 cases]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript without a framework |
| API | Python 3.11, FastAPI, Uvicorn |
| Settings | YAML, checked by Pydantic |
| State | One copy a visitor, in memory |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11.

```bash
cd projects/assistant-team-onboarding-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m teamonboard
```

Then open port 8080 on your machine.

## Technical details

- **Privacy:** no sign-in, no typed text and no file. A cookie holds a random number for your copy of the settings.
- **Limits:** the assistant is made up and nothing connects to ChatGPT. At most 300 visitors and 40 changes each are kept. A restart clears them.
- **Data:** three YAML files in `data/`.
- **Tests:** rights, requests, take back, calls and all 60 cases. One hand answer (case 44) was wrong and was corrected after the code disagreed: the team already had the right.
- **Reading requests:** patterns written for these six texts. Other wording would be missed.
- **Assumption:** an owner's yes arrives with the request; lockdown blocks web search, the agent and event-started tasks here.
- **The count:** "only by adding up" means the request named no patients and lacked no owner's yes. The same author wrote the cases and the code.
- **Left out:** approver screens, typed requests, usage figures and sign-in.
- **Main choice:** leave patient-file holders out through a second group. Not taken: removing their other role, which would break their daily work.
- **Ten times the size:** 4,000 people still fit in memory. Copying the whole hospital for each setting would be the first thing to change.
- **People's data:** here it is invented and held in memory. A real member list and rights belong in the hospital's own systems.
- **Legal duties:** a real hospital has health privacy duties. This page claims to meet none.
