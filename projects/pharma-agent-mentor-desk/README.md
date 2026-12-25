# Pharma Agent Mentor Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pharma-agent-mentor-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A part-time mentor helps pharma staff who are learning to build AI agents. There is a forum to
answer each day and a weekly call with each learner. This app puts the most urgent post first,
finds known problems in the learner's code, drafts the reply and prepares the calls.

**Live demo: [pharma-agent-mentor-desk-demo.tanglement.dev](https://pharma-agent-mentor-desk-demo.tanglement.dev)**

The learners, posts and patient details are invented.

![The forum queue, with a post that contains patient details on top](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharma-agent-mentor-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Forum queue**. The first of seven posts is tagged **Patient data**, because a learner pasted a patient's details into it.
2. Press **Draft reply**, then **Post reply**. It is refused. Press **Remove patient details**, then **Draft reply** and **Post reply** again. Now it posts, and six posts are left.
3. Open **Workspace kernel dies and my GPU quota shows zero** and press **Escalate to Mentor Operations**. The post closes and shows a handover note.
4. Open **1:1 sessions**. Each learner has a call time in the UK and in their own city, their posts and a topic to teach. The top suggests one topic for the group.
5. Open **Check learner code** and press **Check code**. The sample has three problems, on lines 2, 3 and 4.

## Screens

| Screen | What it does |
|---|---|
| Forum queue | Sorts posts by urgency, shows what is wrong, drafts and posts a reply, or passes a fault on |
| 1:1 sessions | Lists the weekly calls with an agenda and a teaching topic for each learner |
| Check learner code | Checks pasted Python for the known problems and gives line numbers |

## Why it is built this way

- **Learner code is read, not run.** The app parses the text and looks at its structure, so pasted code that writes a file does nothing here. Code nested thousands of levels deep still makes the check fail with a server error.
- **A reply is refused while patient details are showing.** The server checks the post and the reply, so going around the page does not help. It knows three patterns: an NHS number with spaces or dashes, a birth date after a word like "DOB", and a name after a word like "patient" or "Mrs". Other forms slip through.
- **The advice comes from fixed rules, not a model.** The same post gets the same draft, and the mentor can see which rule fired and edit the text. The rules look for seven known problems. A clean result means only that none of those was found.
- **Urgency has a fixed order.** Patient details come first, then platform faults, code problems and course questions, and longer waits go first within a group. A platform fault is spotted by a few words such as "quota" in a post without code, so other wording is missed.

![A reply refused because the post still shows patient details](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharma-agent-mentor-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> Q[Queue, replies and sessions in memory]
  Q --> C[Code checks on parsed Python]
  Q --> P[Patient detail patterns]
  A -->|pasted code| C
  C --> D[Draft reply and teaching topic]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML page, no build step |
| Server | Python 3.11, FastAPI |
| Code checks | Python's own `ast` module |
| Data | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11. No database and no key.

```bash
cd projects/pharma-agent-mentor-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn mentordesk.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in, and visitors share one queue. Do not paste real patient details or real keys.
- **The seven problems:** no step limit in a loop, a safety record filed with no human approval, a key written in the code, a high temperature for extraction, model output parsed with no error handling, patient details, and code that does not parse.
- **Easy to fool:** a variable with "approved" in its name counts as a human approval, and a counter in the loop counts as a step limit. The checks help a mentor look. They do not prove that code is safe.
- **Call times:** each learner has a fixed time difference to the UK. It does not follow clock changes.
- **Limits:** a reply or a piece of code can have 6,000 characters. A restart brings the sample data back.
- **Tests:** they cover the code checks, removing patient details, the queue order, the refused reply, escalation and the session list.
- **Not included:** a language model, sign-in and a link to a real forum. This is not a data loss prevention tool.
