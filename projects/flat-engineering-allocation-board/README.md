# Engineering allocation board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flat-engineering-allocation-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Whoever leads engineering has to decide where each engineer and each coding agent works this
quarter, while agent output waits for people to check it. This board shows which initiatives
will miss their date, and whether separate teams' changes still follow the same rules.

**Live demo: [flat-engineering-allocation-board-demo.tanglement.dev](https://flat-engineering-allocation-board-demo.tanglement.dev)**

The insurer, engineers and figures are invented.

![The initiatives table with late dates and waiting agent lanes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flat-engineering-allocation-board/docs/main.webp)

## Try it

1. Press **Reset sample data**. The headline says 2 of 5 initiatives will miss their date.
2. On the **Claims intake triage** row, press "+" for agent lanes. Weeks needed stays at 10, because one engineer has too few review hours left for another lane.
3. Under **Who is where**, set Farah to **Claims intake triage**. Claims now makes its date.
4. Press "+" once on the **Underwriter assistant** row. The headline says all 5 make their date. Type a reason in **Why this allocation** and press **Record decision**.
5. Under **Check a change before it is built**, set **Calls a language model** to **Vendor SDK directly** and **Identifies a policy by** to **Its own row id**. Press **Check this change**. It names the standard broken and the teams that now disagree.

**Draft board update** writes a short summary.

## What it does

| Part | What it does |
|---|---|
| Initiatives | Engineers, agent lanes, review hours, weeks needed against weeks left, and what to do |
| Who is where | Moves an engineer between initiatives |
| Do independent teams still fit together | Standards broken by changes in flight, and conflicts between teams |
| Check a change before it is built | The same checks for a change you describe |
| Board update | A summary from the figures, with an optional next step from a model |

## How the AI is kept honest

- **The figures and verdicts come from code.** The forecast and the standards checks are plain rules, and the model is not asked for either. The limit: the rules are a deliberately simple model of a team.
- **Review hours cap the agents.** An agent lane costs 4, 6 or 10 review hours a week by risk, and an engineer gives at most 24. Lanes beyond that add nothing. The limit: the costs and output rates are assumed, not measured.
- **The model's text is checked before it is added.** It is dropped unless it starts with "next" in any case, has at most 40 words, names a late initiative when one is late, and has no ordinary digits. The limit: word lists cannot be relied on to catch figures or status claims. "Twelve" and "will make its date" pass.
- **Teams are compared with each other.** Two changes can meet the standards and still disagree. The limit: two things are compared, how a policy is identified and how money is stored.

![A checked change with a broken standard and a team conflict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flat-engineering-allocation-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> D[Django JSON views]
  D --> F[allocation.py: forecast]
  D --> S[standards.py: checks]
  D --> N[ai.py: board note]
  D --> Q[(Database file: decisions)]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, Django 5 |
| Serving | gunicorn and WhiteNoise |
| Data | A local database file for recorded decisions; the sample plan is in code |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer, Node 22 and a clone of this repository.

```bash
cd projects/flat-engineering-allocation-board
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
cd web
npm ci
npm run build
npm test
cd ..
export DJANGO_SETTINGS_MODULE=board.settings
sh start.sh
```

Then open http://localhost:8080.

## Technical details

- **Assumptions:** an engineer has a 40 hour week and writes 10 points by hand. A fed agent lane adds 8 points, and review time comes out of hand-written work. A plan allows 0 to 8 lanes per initiative.
- **Decisions:** a reason is required and is cut to 200 characters. The last 20 are kept. They are shared by visitors, cleared by **Reset sample data**, and lost when the app restarts.
- **Privacy:** there is no sign-in, so do not type anything private as a reason. When a gateway is set, a model request names the late initiatives, if any are late. The reason text is not sent. Some malformed gateway replies, such as an empty choices list, make the draft fail.
- **Not included:** real project data, and reading standards from a repository.
