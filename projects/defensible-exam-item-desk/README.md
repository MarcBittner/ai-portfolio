# Defensible exam item desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://defensible-exam-item-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An exam question with a wrong key, or with two answers a candidate can defend, costs appeals and rescoring.
Most of them look fine to the eye. This desk works out each calculation question, names the fault, and shows the
shortest way to a full exam before the date it is frozen.

**Live demo: [defensible-exam-item-desk-demo.tanglement.dev](https://defensible-exam-item-desk-demo.tanglement.dev)**

The questions, the syllabus numbers and the blueprint are invented.

![An item with two defensible answers, next to the list of work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/defensible-exam-item-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 7 of 17 places have an item you can defend. Press the button `Start with` GB-05. 2.5 is right without the sigma shift, and 4.0 is right with it.
2. Press **Draft a repair**, then **Use this version**. The stem now names the shift, and one answer is left.
3. In **What to do, quickest first**, press GB-06. The key is the average of the yields, not their product. Repair it the same way.
4. Press GB-19 and **Leave it out**. The plan now needs a new item, and the time goes up.
5. Change **Control** from 4 to 3 under **Items per domain**. The work on the rest now fits into your time, because the form asks for less.

## What it does

| Part | What it does |
|---|---|
| Exam | Two sample sets: Lean Six Sigma Green Belt and DevOps Essentials |
| What to do, quickest first | The least work that fills the form, with the point where your time ends |
| Edit this item | Change one item and have it checked again |
| Item list | State and first finding of each item, and whether the plan uses it |
| Blueprint and time | Items per domain, levels and minutes per job, yours to change |
| Your own batch | Paste your items and your house terms |

## How the AI is kept honest

- **The numbers decide the key, not a model.** Code reads the values in the stem and works out 16 kinds of question, from DPMO and Cpk to error budgets. Limit: a question outside those kinds is not worked out. If a number is missing, or the stem holds one the formula has no place for, no answer is judged and a person confirms the key.
- **An open convention is a fault.** If the stem does not say sample or population, Cp or Cpk, 28 or 30 days, both readings are worked out. Two options that fit two readings are reported with their names. Limit: only the conventions in `calc.py` are known.
- **A model may draft, the checks decide.** A draft is turned down if it still has a fault, changes a number, moves the right answer, or asks a different question. The rules then draft instead, and the screen says which of the two you read. Limit: for a question without a calculation the meaning is compared by shared words, so your confirmation is still needed.
- **A confirmation belongs to one text.** Edit the item, and it has to be confirmed again. Limit: the desk records that you confirmed it, not why.
- **The plan is worked out, not guessed.** An integer program finds the fewest minutes that meet the blueprint, and keeps two items apart when one gives away the other. Limit: the minutes per job are assumptions you set.

![After the guided path: GB-07 has two answers, and the drafted repair leaves one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/defensible-exam-item-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: batch and decisions] --> A[FastAPI]
  A --> I[items.py: read and check]
  I --> C[calc.py: work it out]
  I --> F[form.py: shortest plan]
  A --> D[ai.py: draft a repair]
  D -->|optional| G[Model gateway]
  D --> I
  F --> B
```

## Stack

| Layer | Choice |
|---|---|
| Checks and API | Python 3.11, FastAPI, Pydantic |
| Plan | SciPy and NumPy |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL`, called with httpx |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/defensible-exam-item-desk
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
uvicorn itemdesk.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no item. The browser stores the batch. With a model connected, a repair sends that one item to it.
- **Model settings:** `LLM_MODEL` and `LLM_API_KEY` are sent when set. A slow or dead address ends in the rule-based draft.
- **Rounding:** an option fits a value within half of its last printed digit.
- **Wrong options:** each is matched with a usual mistake. One that no usual mistake explains gets a remark and stays usable.
- **Misread numbers:** a `Read:` line in the item overrides what was found in the stem.
- **Limits:** 80 items at once, 1,500 characters a field, four options each, one right answer, English.
- **Taking it with you:** the box under **Your own batch** holds the current text with your repairs. There is no file export.
- **Not included:** a check of a key against the syllabus text, results from real candidates, item history, sign-in.
