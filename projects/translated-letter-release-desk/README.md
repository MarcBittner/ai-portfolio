# Translated Letter Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://translated-letter-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Government offices want AI to translate letters to residents. One wrong date can cost a family its benefits, and there are few people who can check. This desk decides each week which letters may go out with a spot check, which a person must read first, and where the reviewers' hours go.

**Live demo: [translated-letter-release-desk-demo.tanglement.dev](https://translated-letter-release-desk-demo.tanglement.dev)**

All agencies, letters, reads and figures are invented.

![This week's letters with a decision and a reason for each, next to the reviewer hours](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/translated-letter-release-desk/docs/screenshot.png)

## Try it

1. **This week** shows 12 kinds of letter. With the hours given, 526 of 1,720 letters wait. In the Haitian Creole box, press **Plan the fixed text**: 26 fewer letters wait this week, and more are freed next week.
2. Open **Interview appointment**, Spanish. It goes out with a spot check. Press **Report a serious error**. The letter stops, and 461 letters that were already sent must be read again.
3. Press **All re-read**, type a name for the corrected version and press **Record the fix**. The log is empty now, so a person reads each letter again.
4. Under **Letters read** type 149 and press **Add to the log**. The spot check is back. With 148 it would not be.
5. On **Check a letter**, press **Show a draft with mistakes**. The Spanish reads well, but March 4 became April 3. Correct it in the text and the check runs again.

## Screens

| Screen | What it does |
|---|---|
| This week | A decision and its reason for each kind of letter, and the hours of each language |
| Check a letter | Drafts a translation, or takes yours, and compares its facts with the English letter |
| Tell the partner | A plain record for the agency: what uses AI, who reads it and why |
| Your own data | Two tables to paste, open as a file or edit. A wrong line is named with its number |

A letter opens a page with its reads, the range of error shares they allow, and the steps after an error.

## How the AI is kept honest

- **A clean log is not proof of zero errors.** The desk takes the highest error share that still fits the reads, with 95% confidence, and compares that with your limit. This assumes the letters were picked at random.
- **Letters that decide about benefits get a human reader.** No log lifts that rule. A text that a translator wrote once can replace the AI draft. Which letters belong here is set in the data by you.
- **A new model or prompt starts at zero.** Reads of an earlier version stop counting, and so do clean reads by someone without a language test. The desk relies on you to record the change.
- **The model does not see the dates.** The browser swaps dates, amounts and numbers for marks before it asks for a draft. The server refuses a draft that loses, repeats or moves a mark. Names are not hidden.
- **The check compares facts, not meaning.** It finds a swapped day and month, a lost deadline or a wrong phone number. A sentence that says the opposite can pass, so people still read.

![A Spanish draft with a wrong date and a wrong phone number, both found](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/translated-letter-release-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Letters and reads] --> R[Decision rules in the browser]
  R --> H[Plan of reviewer hours] --> P[Record for the partner]
  E[English letter] --> M[Facts become marks] --> F[FastAPI]
  F -->|words and marks| A[Model, if connected]
  A --> C[Marks checked] --> K[Fact check in the browser]
  S[Approved sentences] -->|no model| K
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| Model | An address that speaks `/v1/chat/completions`, set in `LLM_GATEWAY_URL` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
cd projects/translated-letter-release-desk
docker build -t translated-letter-release-desk .
docker run -p 8080:8080 translated-letter-release-desk
```

Then open port 8080. To connect a model, pass `LLM_GATEWAY_URL` to the container, and `LLM_MODEL` and `LLM_API_KEY` if it needs them.

## Technical details

- **Without a model:** the draft is put together from sentences in `web/src/phrases.ts`, for Spanish, Vietnamese and Chinese. An unknown sentence stays in English and blocks the letter. The page says which kind of draft you see.
- **The range:** one-sided Clopper-Pearson bounds. Checking the log each week makes a lucky pass a little more likely than 5%.
- **The hours:** re-reads first, then spot checks, planned fixed texts, letters about benefits, and the rest.
- **Privacy:** tables stay in the browser tab. A draft sends the letter's words and marks to the server, and to the model if one is connected. The server stores neither. Do not paste a real resident's letter.
- **Limits:** 200 letters, 5,000 batches of reads, 8,000 characters a letter. Model calls stop at 300 a day.
- **Not legal advice:** the rule for benefit letters is stricter than a log, but your counsel decides what applies.
- **Not included:** sign-in, a link to a letter system, history between weeks. The sample translations were not reviewed by a certified translator.
