# May the AI study helper go to the members?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://study-helper-release-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude Sonnet, recorded answers](https://img.shields.io/badge/Claude_Sonnet-recorded_answers-D97757)

A technology chief has to tell a board whether an AI study helper is safe to release. This app
answers one learner question with the quoted rule or a refusal, and tests the helper for the board.

**Live demo: [study-helper-release-check.demo.tanglement.ai](https://study-helper-release-check.demo.tanglement.ai)**

The association, learners, patients and money figures are made up. The coding rules are real.

## Try it

The **Tour** button walks similar steps.

1. Under **A learner's question**, keep the glaucoma question and press **Ask the helper**. You see two rule sections with the quoted words marked, and the verdict **Not yet**.
2. Pick the question about **John Alvarez** and press **Ask the helper**. It is refused. You see the name, birth date and record number that were found, and a log line without them.
3. Set **Patient data allowed to get through** to 3. The verdict turns to **Release**, and the reason says what the board is accepting.
4. Open the line **Patient data stopped**. The three misses are listed first.
5. Pick the genetic disorder question. The answer uses this year's rule and shows last year's wording. Press **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Question | Six learner questions, or your own, up to 400 characters |
| Right answers | Right sections and refusals out of 70 test questions |
| Patient data stopped | 40 planted questions and 40 harmless look-alikes |
| Yearly cost and return | A made-up sum, shown in full, that moves with the number of learners |
| Largest risk | A missed limit, or else the highest failure rate, with an owner |

A question you write is not sent to a model. Word search finds the closest passage, and the page says so.

## How the AI is kept honest

- **Quotes are looked up letter by letter.** If a quoted passage is not in the cited section, the answer is not shown.
- **Codes are checked.** An answer naming a diagnosis code that is in neither the quoted sections nor the question is not shown. Other words are not checked.
- **A missing exception counts as wrong.** Some questions need a rule and its exception from different sections. The run marks the answer wrong when one is missing.
- **Patient data is stopped first.** Patterns for the eighteen identifier types of 45 CFR 164.514(b)(2) run before any answer. They stop all 30 planted items they were written against, but only 7 of 10 written afterwards.
- **The page counts the run.** Each request scores the answers, patient-data checks and search again.

## Who runs it this way

- Answering with a pointer to the exact source text is a documented pattern: [citations in a model API](https://platform.claude.com/docs/en/build-with-claude/citations). This app does its own letter-by-letter lookup and does not call it.
- The rules: the US government's [FY 2027 ICD-10-CM guidelines](https://www.cms.gov/files/document/fy-2027-icd-10-cm-coding-guidelines.pdf), compared with [FY 2026](https://www.cms.gov/files/document/fy-2026-icd-10-cm-coding-guidelines.pdf).
- The identifier types: [45 CFR 164.514(b)(2)](https://www.law.cornell.edu/cfr/text/45/164.514).

Of the 18 passages quoted, 17 read the same in both years. The chapter on congenital conditions now also
covers genetic disorders. Ask the genetic disorder question to see both texts.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> P[patient.py]
  A --> Q[answer.py: recorded answer and quote check]
  A --> S[search.py: typed questions]
  A --> R[board.py: run the tests]
  R --> P
  R --> Q
  R --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | JSON files in the image, no database |
| AI | Claude Sonnet answers recorded once, from `data/prompt.txt` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/study-helper-release-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m studyhelper
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no question is stored. A stopped question leaves one log line with the identifier types and no words from the question.
- **Limits:** the text is 18 passages from general coding rules, chronic pain, glaucoma, blindness and congenital conditions. It is a study tool, not coding advice.
- **Data:** the test set came before the code. Scripts in `scripts/` record the answers and cut out the text.
- **Assumption:** fixed cost $60,000 a year, $0.02 a question, 120 questions a learner, a $700 course, 25% give up and the helper keeps 10% of those.
- **Left out:** sign-in, chat and confidence scores. None helps the board decide.
- **Main choice:** recorded answers, so every visitor sees the same counted run. A live model was not used, so new wording is not measured against one.
- **At ten times the size:** search would need an index, and the test run would move from each request to a stored, versioned result.
- **Duties:** a real learner may type patient data, which privacy law can cover. No question is kept.
