# Guidance in force desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guidance-in-force-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Housing agency staff ask an AI assistant about the rules. The rules change by notice, and the old wording stays in the library.
This app picks the wording in force on the dates of the case before a model reads anything. When a new notice arrives, it
finds the answers already given that are now wrong.

**Live demo: [guidance-in-force-desk-demo.tanglement.dev](https://guidance-in-force-desk-demo.tanglement.dev)**

The agency, handbook, notices and people are invented. None of it is a real housing rule.

![A case answered from the notice in force, next to the older text a plain search would quote](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guidance-in-force-desk/docs/screenshot.png)

## Try it

1. The first case is open. The rule in force says $50,000. The red box shows the $5,000 text that a search without dates would quote.
2. Set **Action takes effect** to June 30, 2026 and press **Find the rule in force**. The notice had not started, so the $5,000 handbook text governs.
3. Press **Medical costs**. The desk asks when the application was received, because two wordings are possible. Fill in **Application received** with May 20, 2026 and ask again: 3 percent. With July 20, 2026 it is 10 percent.
4. Press **Publish notice**. Two of the sample answers turn **Out of date**. The same questions asked for 2026 dates stay right. Press **Answer again**, then **Copy correction**.
5. Press **Run release check**. After the sample notice the desk is right on 14 of 15 questions, and the last expected answer is stale and needs a person. The same search is right on 10 without dates, and on 8 if it takes the newest wording.

## What it does

| Part | What it does |
|---|---|
| The case | Takes a question, a program and two dates |
| The rule in force | Shows the answer, its source, and why each other wording does not govern |
| A new notice arrives | Reads a pasted notice and names the line that is wrong |
| Answers already given | Checks each saved answer again on its own dates |
| Before you release it | Runs fixed questions with expected sources |

## How the AI is kept honest

- **The model sees only wording in force.** Code settles start dates, end dates, programs and rescinded sections first. It sends at most three sections. It relies on the dates the user enters.
- **A model answer needs a quote.** The quote must be in the cited section, and figures in the answer must be in the quote or the question. If not, the screen shows the rule's own words and the reason. This does not catch a wrong reading that uses the right figures.
- **Unclear order goes to a person.** If one notice was issued later but another starts later, the desk shows both and gives no answer.
- **Personal data is removed by pattern.** Social Security numbers, phones, emails, birth dates, street addresses, record numbers and titled names are replaced before the call. A name with no title or role word before it, or an address in lower case, gets through. The screen shows the text that was sent.
- **It works without a model.** If none is connected or it fails, the desk quotes the closest sentence of the rule, and the screen says so.

![A new notice is published and earlier answers are marked out of date](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guidance-in-force-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: case, notices, answers] -->|JSON| A[FastAPI]
  A --> P[Personal data removed]
  P --> V[Version rule: dates and program]
  V --> S[Vector search over wording in force]
  S --> M[Language model, optional]
  M --> C[Quote and figure check] --> B
  S -->|no model or failed check| Q[Quoted rule] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Front end | TypeScript, React 19, Vite |
| Back end | Python 3.11, FastAPI, Pydantic |
| Search | TF-IDF vectors and cosine similarity in NumPy |
| Model | A chat completions endpoint, called with httpx |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```sh
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/guidance-in-force-desk
docker build -t guidance-in-force-desk .
docker run --rm -p 8080:8080 guidance-in-force-desk
```

Open http://localhost:8080. To use a model, pass `LLM_GATEWAY_URL` with the base address of a server that answers `/v1/chat/completions`, and `LLM_MODEL` and `LLM_API_KEY` if it needs them.

## Technical details

- **Privacy:** the server stores no questions, notices or answers. They stay in the browser's local storage, with the question saved after removal. **Reset sample data** clears them.
- **Limits:** 20 notices, 200 saved answers, 2,000 characters per question, 2 MB per request.
- **Search:** the vectors are word weights, not neural embeddings. They need shared words or a short list of synonyms. A question that shares too little gets no answer.
- **Data:** one handbook with 15 sections and three notices, in `src/inforce/library.py`.
- **Tests:** version cases worked out by hand, bad notices, bad model replies, a dead model address, a model that refuses, and recheck after a notice.
- **Not included:** sign-in, a shared audit log, PDF import, and a measured score for model answers. A recheck looks at the section an answer cited, so a new section that also matters is not flagged.
