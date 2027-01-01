# Coaching practice: what do you ask next?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coaching-next-question.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineering leader brings you a problem. What you say next shapes what they do.
You pick your sentence three times and see the answer, the step they choose and how it went two weeks later.

**Live demo: [coaching-next-question.demo.tanglement.ai](https://coaching-next-question.demo.tanglement.ai)**

The three leaders, their records and their answers are made up.

![A conversation with the leader's last two weeks beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coaching-next-question/docs/screenshot.png)

## Try it

1. Choose **Nadia, new director of engineering** and press **Start the conversation**. Her work is under **Their last two weeks**.
2. Say "When you say faster, what would you see in a normal week that you don't see now?", then "What would have to be true for you to let a change go out without reading it?", then "What's the first decision you'll hand over, and who decides what after that?". You get **Note for Nadia**, and **Two weeks later** reads **Step kept**.
3. In the note, press the underlined **28**. The record shows only the changes behind that number. **Back to the sentence** returns you.
4. Press the first **Choose differently here**. Say "I'd hand approval for one area to your strongest engineer this week.", then "Write down what a safe change looks like, and let a second engineer approve anything that fits.", then "Tell the team on Monday that they approve each other's changes, and you only see the risky ones.". The step is not kept, the coach asks what got in the way, and **Two endings, side by side** compares both.

## What it does

| Part | What it does |
|---|---|
| First screen | Choose one of three leaders |
| Conversation | Three points with three sentences each. Under each answer, **What the sentence did** |
| Their last two weeks | 40 code changes with who approved them and how long they waited, a calendar, and who was told what |
| Note | The goal, what lay behind it, the step in the leader's words, its day, its sign, and the next question |
| Two weeks later | The step was kept, half kept or not kept. A step not kept becomes smaller |
| Two endings | Your last two runs, side by side |

## Who runs it this way

A public handbook page on [coaching](https://handbook.gitlab.com/handbook/leadership/coaching/) asks for open questions that start with what or how, one at a time and brief. It warns against leading and why questions, and says to ask permission before giving a suggestion.

Its page on [delegation](https://handbook.gitlab.com/handbook/leadership/effective-delegation/) calls delegation a shift of decision-making authority, says delegation without follow-through is abandonment, and warns of taking the work back.

## Why it is built this way

- **No sentence is marked wrong.** Each is something a good leader says. The line under it describes the sentence, never the person, and there are no points.
- **Advice has its place.** With Tom, time is short. Once he has said what lies behind his goal, advice after "May I tell you what I would do?" leads to a kept step. The same advice unasked gets a yes and no action.
- **Numbers come from rows.** Sentences hold placeholders, and `engine.py` counts each one from the record. A test walks every path and fails on a number the record does not give.
- **Endings follow from two things.** Whether the leader has said what lies behind the goal by the second pick, and what you say third. A test reaches all of them.
- **The text is fixed.** No AI answers here.

![Two endings for the same leader, side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coaching-next-question/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|leader and three letters| A[api.py, FastAPI]
  A --> E[engine.py: count and assemble]
  E --> R[records.py: two weeks of rows]
  E --> T[talks.py: written conversations]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS, JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | Python modules. No database |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/coaching-next-question
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m nextquestion
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing you pick is stored. The browser holds your run and a reload clears it. The server's access log shows addresses and requests.
- **Limits:** three leaders, three points, fixed sentences. You cannot type your own. Which ending follows is the author's judgment, not a finding.
- **Data:** waiting time is clock hours, weekends included.
- **Tests:** every path and figure, and refused choices. The page has no automated test.
- **Assumption:** the reader coaches.
- **Left out:** chat, scores, booking and reports to an employer.
- **Main choice:** written conversations over a live model. A model would take any sentence, but its answers could invent facts about the record.
- **At ten times the size:** move conversations and rows into data files.
- **People's data:** none is held. Real coaching notes would need consent, access control and a deletion date before any were stored.
