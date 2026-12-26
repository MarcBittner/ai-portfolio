# Code copying exhibit check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://code-copying-exhibit-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

In a dispute over copied software, an analyst lists the passages that look the same on both sides.
If one of them comes from a public library, the whole exhibit suffers under cross-examination.
This tool tests each entry first, and finds shared code that the analyst missed.

**Live demo: [code-copying-exhibit-check-demo.tanglement.dev](https://code-copying-exhibit-check-demo.tanglement.dev)**

The two code bases, the libraries and the exhibit are invented.

![An exhibit with seven entries, most of them marked for correction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/code-copying-exhibit-check/docs/screenshot.png)

## Try it

1. Read the dark box. A plain comparison says 73% of the accused code matches, but 30% can be defended. Press **Open the first problem**. Entry 1 cites a whole file. Press the blue button that starts with **Cite**.
2. Press **Next problem**. The accused side had this code first. Press **Take it out**, and do the same for entries 4, 5 and 6.
3. Entry 7 was called public. Its three yellow lines are not in the public library, and both sides have them. Press the blue button that starts with **Put**.
4. Press **Next problem**. This passage has new names and has moved, so nobody cited it. Press **Add to the exhibit**, write one sentence about it and press **Save the sentence**. Do the same with the last one.
5. Press **Write the memo**. It has the lines, the reasons and the questions to expect.

## What it does

| Part | What it does |
|---|---|
| The exhibit | Entries with their lines, the analyst's call and what this check says |
| Entry view | Claimant, accused and public code side by side, the shared marks, and the question to expect |
| Keep the call | Overrules the check with a written reason, which goes into the memo |
| What the check relies on | Access date, public sources and thresholds; a change checks the exhibit again |
| The memo | For our own exhibit, or as a rebuttal of the other side's |
| Use your own code | Java, C#, C++, JavaScript or TypeScript, Python and SQL files |

## Why it is built this way

- **Renaming and moving do not hide a passage.** Names, numbers and texts become placeholders before the search, and runs of 25 code tokens or more are matched in any order. The limit: code rewritten line by line, or in another language, is not found.
- **A match is not enough.** A passage needs marks that a common shape does not explain, such as unusual numbers, invented names, comment wording or a shared spelling mistake. The limit: the weights and word lists are rules of thumb, and you can change how many marks count.
- **Public code is taken out line by line.** If both sides changed the same public code in the same way, only the changed lines stay. The limit: it knows only the sources you supply, and a line that differs from them only in its names counts as public.
- **Dates can turn a match around.** Accused code that is older than ours, or older than the first access, falls. The limit: dates are taken as you enter them.
- **The memo stops where an expert must stop.** It says what both sides share, not who copied. Words such as "stole" in an entry are named as open points. The limit: this is a word list.

![Three lines that both sides added to the same public library](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/code-copying-exhibit-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page] -->|exhibit and code| A[FastAPI]
  A --> L[lexer.py: tokens and comments]
  L --> M[match.py: shared runs in any order]
  M --> J[judge.py: marks, sources, dates, entries]
  J --> W[memo.py: reasons, questions, memo]
```

## Stack

| Layer | Choice |
|---|---|
| Check | Python 3.11, standard library only |
| Server | FastAPI, Uvicorn, Pydantic |
| Page | TypeScript, React 18, Vite |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/code-copying-exhibit-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn exhibitcheck.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the code goes to the server for each check, is compared in memory and is not stored or run. The work itself stays in the browser tab. For code under a protective order, run a copy on the review machine. It needs no network.
- **Limits:** 250,000 characters, 60,000 code tokens and 60 files a side, 100 entries. Very repetitive code is compared only in part, and the page says so.
- **Reading code:** it splits text into tokens and does not parse the language. Import lines are left out.
- **Tests:** short cases worked out by hand for each rule, and the line account of the sample counted by hand.
- **Not included:** repository history import, scanning public code on the web, binaries, sign-in. It is not legal advice.
