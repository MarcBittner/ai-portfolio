# Course Content Drift Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://course-content-drift-review-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Training lessons go out of date without anyone noticing. A pricing lesson still says $49 after
the price became $59, and a sales script still promises the old trial. This app finds those
sentences, drafts the correction, and holds it until a person approves.

**Live demo: [course-content-drift-review-desk-demo.tanglement.ai](https://course-content-drift-review-desk-demo.tanglement.ai)**

All courses, lessons, prices and policies are invented.

![The review queue with stale sentences and their corrections](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/course-content-drift-review-desk/docs/main.webp)

## Try it

1. Press **Scan lessons**. The app reads seven lessons and scripts and puts nine corrections in the review queue. The lesson that already states the new trial length is not flagged.
2. Read the first card. The stale words are struck through, the new ones stand next to them, and a line below says how the draft was made.
3. Press **Draft with a model** on that card. A language model rewrites the sentence, and the line below says whether its draft was kept, rejected or unavailable.
4. Press **Approve** on one card and **Reject** on another. The page says "the lesson text is updated" for the first and "the lesson is unchanged" for the second. Open the lesson under **Courses** to see it.
5. Under **Current product facts**, change **List price per seat** to 69 and press **Save and rescan**. The price sentences are now corrected to 69, and one you had approved at 59 comes back.

## What it does

| Part | What it does |
|---|---|
| Current product facts | Holds the five values the lessons are compared with |
| Review queue | Shows each stale sentence with its correction, to approve or reject |
| Courses | Shows the lesson text as it is now, with a count of stale sentences |
| Activity | Lists recent decisions and recent scans with their results |

## How the AI is kept honest

- **The model does not decide what is stale.** Fixed text patterns find the old value, and a rule swaps in the new one. The model only rewrites that one sentence, and only when you ask. The limit is the patterns: a stale claim worded in a way they do not expect is missed.
- **A model draft without the new value is dropped.** So is one that runs over several lines or past 400 characters, and the earlier draft stays. The check looks for the value as text, so a draft that says 590 passes for 59, and other wrong facts in the sentence pass too.
- **A lesson changes only after someone presses Approve.** The model's draft waits in the queue with a note to check the wording. There is no login, so that someone can be any visitor.
- **An approval does not overwrite newer text.** If the sentence is no longer in the lesson, the approval is refused and the page asks for a rescan. An edit elsewhere in the same lesson does not stop it.
- **The app works without a model.** If none answers, the rule-based correction stays and the card says so. It is correct but can read less naturally.

![A model draft with its label, waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/course-content-drift-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|GraphQL and REST| D[Django app]
  D --> Q[Scan queue, one worker]
  Q --> S[(SQLite)]
  D --> S
  D -->|one sentence| M[Model gateway]
  M --> C[Draft check] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Server | Python 3.12, Django 5, Graphene for GraphQL, Gunicorn |
| Data | SQLite, through the Django ORM |
| AI | A language model behind the address in `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer and Node 20. A model is optional.

```bash
pip install -e ".[dev]"
cd frontend
npm install
npm run build
cd ..
export LLM_GATEWAY_URL=http://127.0.0.1:9   # your own model gateway, or leave as is for none
PYTHONPATH=src python -m desk.boot
PYTHONPATH=src gunicorn drift_desk.wsgi
```

Open port 8000 on your machine. Run the tests with `pytest -q`.

## Technical details

- **Privacy:** there is no login, and visitors share the same lessons and decisions. **Draft with a model** sends the sentence, the old value and the new value to the gateway, plus the visitor's network address so that the gateway can limit use. If `LLM_GATEWAY_URL` is not set, the demo's own gateway is used.
- **Scans:** a scan runs in the background, and its status and result are stored. The queue itself is in memory, so a scan that was waiting during a restart is not picked up again.
- **Rejected items:** a rejection leaves the sentence stale, so the next scan suggests it again.
- **Decisions:** a card can be decided once. A second decision gets "already decided".
- **Limits:** the page shows the last 20 decisions and the last 5 scans. Request protection against forged forms is off, because there are no accounts to protect.
- **Data:** seven lessons in three courses, loaded at the first start. **Reset demo** loads them again for everyone.
- **Tests:** 19 pass. They cover detection, decisions, conflicts, the draft check and the web endpoints.
- **Not included:** user accounts, import from a real course system, and a separate queue service.
