# Lesson draft mastery gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lesson-draft-mastery-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A lesson written with AI can look finished while its quiz gives the answers away, or asks about
something the lesson does not teach. This app shows a course designer both faults, helps repair
them, and builds the course file when nothing holds it back.

**Live demo: [lesson-draft-mastery-gate-demo.tanglement.dev](https://lesson-draft-mastery-gate-demo.tanglement.dev)**

The lesson, its standards and its mistakes are invented.

![Two students take the mastery check of an AI-drafted lesson, with six things to fix before the LMS](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lesson-draft-mastery-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. A student who skipped the lesson and picks the longest answer gets 8 of 9 and passes. A student who learned it is sure of 7, and 8 are needed.
2. Under **Start here**, press **Cut the explanation out of 7 keys**. The longest answer now gets 3.7 of 9 on average. The words that were cut become feedback after the question.
3. Press **Change the key to D**. The lesson backs D for question 6, but the draft had marked B.
4. Question 8 tests something the lesson does not say. The line under **Remove the question** warns that objective 3 would drop to 2 questions. Press **Draft the missing passage** instead, read it, and press **The passage is right, keep it**.
5. Press **Remove the sentence**, **Take the picture out**, then **Build the LMS package**. Your browser saves `lesson-package.imscc`, and the page reports 9 questions and 9 matching keys.

## Screens

| Screen | What it does |
|---|---|
| Mastery check | Six ways to answer without the lesson, and what each picks on each question |
| Objective map | Objective, its questions, and the words of the lesson that teach each one |
| Lesson page | The lesson for students, with a mark on paragraphs that a question rests on |
| Edit or paste a draft | Your own draft, typed, pasted or opened from a text file, checked while you type |

## How the AI is kept honest

- **A question must point to words that are in the lesson.** The check looks up the quoted passage and compares its words with the key. If another answer fits clearly better, the key comes into doubt. The limit: it compares words, not meaning, so a person can overrule it.
- **A model's rewrite is tested before you can use it.** Code looks for its passage in the lesson, for a key that stands out by length, echo or absolute words, and for new faults in the draft. A refused rewrite is replaced by the fixed rule where the rule can help. The limit: a wrong answer in good form can pass.
- **New lesson text waits for a person.** A drafted passage holds the build until you press the button that says you read it. The limit: the app records no name.
- **The page says who wrote it.** Each rewrite or drafted passage is marked as written by a model or made by a fixed rule, with the reason. The limit: the mark goes away with your next change.

![After the guided path: the finished check, and the package read back with 9 questions and 9 matching keys](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lesson-draft-mastery-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[Draft as text] --> P[parse.ts]
  P --> C[check.ts and shortcuts.ts]
  C --> U[React page]
  U -->|fixes.ts changes the text| D
  U --> Z[cartridge.ts: course file]
  U -->|one question or passage| A[FastAPI]
  A -. optional .-> M[Model gateway]
  M -. reply .-> J[ask.ts tests the reply]
  J --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 19, Vite |
| Course file | Common Cartridge 1.1 with QTI 1.2, zipped with fflate |
| Server | Python 3.11, FastAPI, httpx |
| AI | Optional OpenAI-compatible gateway, `LLM_GATEWAY_URL` |
| Tests | Vitest with jsdom, pytest, ruff |

## Run it

Needs Node 22 and Python 3.11 or newer.

```bash
cd projects/lesson-draft-mastery-gate/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn masterygate.main:app --port 8080
```

Then open http://localhost:8080. For a model, set `LLM_GATEWAY_URL` before the last line. Optional: `LLM_MODEL`, `LLM_API_KEY`.

## Technical details

- **The chance of passing** by each of the six shortcuts is computed exactly from the chance on each question, the pass mark and the tries. A shortcut above 5% holds the build. Tries count as independent.
- **Other holds:** too few questions for an objective, a decision objective with no case question, figures without a source, missing picture descriptions, unclear licences, skipped heading levels, vague link text and videos with no word about captions.
- **Privacy:** the draft stays in your browser. A model request sends the lesson text, the objective and that question. The server passes them on, with your network address as a visitor id, and stores no draft.
- **Limits:** the checks are written for English and for multiple-choice questions with one key. Links are not opened. A clear result covers only the six shortcuts. The course file has not been tried in a live LMS. Pictures in your own drafts are named in the file but not included.
- **Not included:** sign-in, shared drafts, other question types, sending the course to an LMS.
