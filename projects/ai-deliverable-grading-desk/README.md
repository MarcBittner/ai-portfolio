# AI deliverable grading desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-deliverable-grading-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An AI assistant can hand back a spreadsheet, memo or slide deck that looks finished and has
wrong figures in it. This app helps a person check one against its source and record
feedback in a fixed shape.

**Live demo: [ai-deliverable-grading-desk-demo.tanglement.dev](https://ai-deliverable-grading-desk-demo.tanglement.dev)**

The data is invented, and the answers were written by hand with planted mistakes.

![A spreadsheet answer with wrong cells and the automatic checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-deliverable-grading-desk/docs/main.webp)

## Try it

1. Open **Regional sales summary**. Press **Confirm** on each automatic check.
2. Press the cell that shows 23.1. Type =(C4-B4)/B4*100 under Suggested fix and press **Test formula**. It gives 30, matching the source.
3. Write a comment and press **Add note**.
4. Give the three scores and their reasons. Set Accuracy to 2, pick "needs edits" as the verdict and press **Submit review**.
5. Read the new row under Feedback records, and use **Download JSONL**.

## What it does

| Part | What it does |
|---|---|
| What was asked | Shows the request and the source table |
| The AI answer | Shows a spreadsheet, memo or slides, with cells and sections you can pick |
| Automatic checks | Tests figures, formulas, sections and length limits |
| Your notes | Adds your own issue with a place, criterion, severity and fix |
| Scores and verdict | Accuracy, quality and usability from 1 to 5, and a verdict |
| Feedback records | Lists submitted reviews and exports them |

## Why it is built this way

- **Code checks what can be counted.** Sheet cells are recalculated, and figures in a memo or deck are looked up in the source and request. Limit: a listed number used in the wrong place passes, and tone and advice are left to the person.
- **A check is a proposal.** You confirm it or dismiss it with a reason. Limit: the reason is free text and nothing judges it.
- **Scores must agree with the findings.** With a confirmed major check or a major note, that criterion cannot score above 3 and the verdict cannot be "use as is". Limit: a person can dismiss a check, which takes it out of this rule.
- **The server checks the review again.** Sent from the page without its decisions or scores, a review is refused with the reasons. Limit: a hand-made request can slip past, and there is no sign-in.
- **A suggested formula can be tried.** It is calculated on a copy of the sheet. Limit: only arithmetic, cell references, SUM and AVERAGE are understood.

![Submitted feedback records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-deliverable-grading-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> C[Checks and formula reader]
  S --> R[Review rules]
  R --> F[In-memory records]
  F --> J[JSON and JSONL]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React, built with Vite |
| Server | Node's built-in HTTP module |
| Storage | In memory |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **No model call:** the three answers are fixed data.
- **Records:** all visitors share one list of up to 200 records. **Reset demo** clears it for everyone, and a restart does too. Do not type anything private.
- **Exports:** records as JSONL, and the spreadsheet answer as CSV.
- **Figure lookup:** it reads digits. A number written as a word is not checked.
- **Tests:** they cover the checks, the formula reader, the review rules and the API.
- **Not included:** no file upload, no new tasks from the page and no saved database.
