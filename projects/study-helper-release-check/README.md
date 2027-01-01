# May the AI study helper go to the members?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://study-helper-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude Sonnet, recorded answers](https://img.shields.io/badge/Claude_Sonnet-recorded_answers-D97757)

A technology chief has to tell a board whether an AI study helper is safe to release. This app
answers one learner question with the quoted rule or a refusal, and tests the helper for the board.

**Live demo: [study-helper-release-check-demo.tanglement.dev](https://study-helper-release-check-demo.tanglement.dev)**

The association, learners, patients and money figures are made up. The coding rules are real.

![One learner question answered, beside the page for the board](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-helper-release-check/docs/screenshot.png)

## Try it

The **Tour** button walks similar steps.

1. Under **A learner's question**, keep the glaucoma question and press **Ask the helper**. You see two rule sections with the quoted words marked, and the verdict **Not yet**.
2. Pick the question about **John Alvarez** and press **Ask the helper**. It is refused. You see the name, birth date and record number that were found, and a log line without them.
3. Set **Patient data allowed to get through** to 3. The verdict turns to **Release**, and the reason says what the board is accepting.
4. Open the line **Patient data stopped**. The three misses are listed first. Press **Reset sample data**.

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

![The board page with the missed patient data listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-helper-release-check/docs/detail.png)

## Who runs it this way

- Answering with a pointer to the exact source text is a documented pattern: [citations in a model API](https://platform.claude.com/docs/en/build-with-claude/citations). This app does its own letter-by-letter lookup and does not call it.
- The rules: [sample pages of the FY 2027 ICD-10-CM guidelines](https://aapcperfect.s3.amazonaws.com/0691bfc6-725a-408e-beb5-a8a398d6c5b9/e2e4e208-075e-4f1e-8239-6dc36b505b39/d3971e29-60f1-4721-9a79-d8a493ffcf12.pdf), a publisher's public copy of a US government text.
- The earlier year: [sample pages of FY 2025](https://aapcperfect.s3.amazonaws.com/0691bfc6-725a-408e-beb5-a8a398d6c5b9/10c363d1-0361-4e5c-8f5e-7b7036a6b4e2/43362c37-0ae5-4b1e-be67-c1251dd54c15.pdf).
- The identifier types: [a university's copy of the HIPAA list](https://s3.amazonaws.com/rfums-bigtree/files/resources/guidelines-and-definitions-hipaa-phi-and-list-of-i-2.pdf).

The government's own files and the FY 2026 edition could not be opened when this was built. Twelve of
the 17 passages read the same in the FY 2025 pages. The other five are not in those pages, so they
were not compared. No changed passage was found, and none is shown.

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
- **Limits:** the text is 17 passages from general coding rules, chronic pain syndrome, glaucoma and blindness. It is a study tool, not coding advice.
- **Data:** the test set came before the code. Scripts in `scripts/` record the answers and cut out the text.
- **Assumption:** fixed cost $60,000 a year, $0.02 a question, 120 questions a learner, a $700 course, 25% give up and the helper keeps 10% of those.
- **Left out:** sign-in, chat and confidence scores. None helps the board decide.
- **Main choice:** recorded answers, so every visitor sees the same counted run. A live model was not used, so new wording is not measured against one.
- **At ten times the size:** search would need an index, and the test run would move from each request to a stored, versioned result.
- **Duties:** a real learner may type patient data, which privacy law can cover. No question is kept.
