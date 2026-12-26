# Study report statement check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://study-report-statement-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An AI tool can draft the results section of a clinical study report in seconds. A medical writer then
has to trace each number back to the source tables, and again when the tables change. This page does
that tracing. It says which sentences go against the tables, repairs them, and hands a person the wording it cannot settle.

**Live demo: [study-report-statement-check-demo.tanglement.dev](https://study-report-statement-check-demo.tanglement.dev)**

The trial, its tables and the draft are invented.

![A drafted results section with the wrong sentences marked and the reason under each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-report-statement-check/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says **Not yet**: 5 of 11 sentences are wrong, 1 needs a person and 2 required results are missing.
2. Press the red sentence about nausea. Its table opens and shows that the two doses were swapped.
3. Press **Repair what is wrong**. Each new sentence shows the old one and who wrote it. "Most cases of nausea were mild" is left, because no table gives severity. Press **I checked this myself** and the page turns to **Ready**.
4. Press **Load the new data cut**. Two sentences are now marked **Out of date**. Your own check is asked for again.
5. Press **Test it on this section**. It changes the cited cells one digit at a time and counts the changes it notices.

## What it does

| Part | What it does |
|---|---|
| The section, sentence by sentence | Marks each sentence as agreeing, wrong, out of date or for a person, with the reason |
| Source table | Opens under a sentence, with the cited cells marked |
| Required results the section leaves out | Lists cells marked as required that the text does not report |
| How far can you trust this check? | The one digit test, and 118 sentences labelled by hand with the mistakes shown |
| Check your own text | Takes your section, your tables and your significance level |
| Copy the check record | A plain text record, one entry for each sentence |

## How the AI is kept honest

- **The model writes and the code decides.** A model's sentence is used only if its numbers and comparisons pass the check and it still reports the same result. After two tries, fixed rules write the sentence from the cells. The limit: a pass means the sentence agrees with the cells, not that it reads well or belongs in the report.
- **A number needs the right cell.** The check reads the result, group, visit, analysis set and statistic from the words around a number. A true number under the wrong dose is wrong. The limit: it knows only the names listed in the tables.
- **Unknown wording goes to a person.** A word that is neither plain report wording nor found in the tables, such as "women" or "after the first dose", stops the pass. The limit: it reads words and not grammar, so "of the patients reported with nausea, 21.7% received 100 mg" passes.
- **A result left out is asked for.** The sample draft skips the 50 mg result with p = 0.052, and the page asks for it. The limit: someone has to mark the cell as required.
- **It shows its own mistakes.** Of 66 faulty sentences, 35 were called wrong, 28 went to a person and 3 were passed. Of 52 correct ones, 1 was called wrong and 9 went to a person. The limit: the author wrote and labelled them, and the rules were adjusted on most. All 3 passes are among the 14 faulty ones written after that.

![After a new data cut: the sentences that were right before are marked out of date, with the source table open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-report-statement-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> R[read.py: numbers, groups, results]
  R --> C[check.py: compares with the cells]
  A --> I[ai.py: draft and repair]
  I -. optional .-> M[Model gateway]
  I --> C
  I --> W[write.py: fixed sentences]
```

## Stack

| Layer | Choice |
|---|---|
| Check and API | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | TypeScript, React 18, Vite |
| AI | Optional chat endpoint in `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/study-report-statement-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
uvicorn csrcheck.main:app --app-dir src --port 8080
```

## Technical details

- **Without a model:** drafts and repairs come from fixed rules, and the page says so and why. `LLM_GATEWAY_KEY` and `LLM_MODEL` are optional.
- **Privacy:** the server stores no text. The last section is kept in your browser. With a model connected, drafts and repairs send it the tables, and repairs also send the wrong sentences.
- **Rounding:** a number may have fewer decimals than its cell, rounded half up, and not more.
- **Limits:** 8,000 characters, 80 sentences and 400 cells at a time, and 40 model calls in ten minutes for all visitors together. English only.
- **Not included:** reading Word files or statistical output, sign-in, and a medical judgement of any kind.
