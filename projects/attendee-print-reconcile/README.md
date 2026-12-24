# Attendee Badge Print Reconcile

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://attendee-print-reconcile-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Name badges for an event go to print days before the doors open, and guests keep registering,
cancelling and changing their details. This page compares the registration export, the client's
list and the print file, and tells the registration desk which badges to print, reprint and pull.

**Live demo: [attendee-print-reconcile-demo.tanglement.dev](https://attendee-print-reconcile-demo.tanglement.dev)**

The event, its guests and their companies are invented.

![The headline, the five piles and the first open question](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attendee-print-reconcile/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 67 badges are printed: 8 are now wrong, 4 guests have none, and 5 questions wait. The box on **VLOOKUP on email** shows who a plain lookup gets wrong. One is the chief executive, who would have no badge. A lookup on the confirmation number does better and misses one, Dan Kim, who registered twice.
2. Open **Reprint**. Each old badge stands beside the new one, with the reason. Then open **Ask first** and answer: **One person**, **One person**, **Print a badge**, **Coming**, **Not coming**.
3. Press **Download the run for Excel**. The workbook has a sheet for the printer and one for the badges to take off the table.
4. Press **Mark this run as printed**, then **Load the Tuesday 06:30 export**. Only the night's changes are left: 2 to print, 1 to reprint, 1 to pull.
5. Press **Reset sample data** again. Under **Or take a sample export**, pick **Export with a date filter left on**. The page stops, because 65 printed badges have no row in it, and pulls nothing.

## What it does

| Part | What it does |
|---|---|
| Ask first | Shows the rows that disagree side by side, and writes the questions for the client |
| Print, Reprint, Pull, Leave | The four piles, with the reason for each badge |
| This print run | Saves the workbook, or marks the run as printed so that the next export is compared with it |
| Every row is accounted for | Counts that add up to the rows of the export and to the printed badges |
| House rules | Who gets a reprint for a new job title, and whose title counts |
| The three files | Your own .xlsx, .csv or pasted rows, with a choice of columns. |

## Why it is built this way

- **Two facts join two rows.** The name must match, or be a known short form such as Dan for Daniel. The email must match too, or both company and title. A near match becomes a question. Limit: the list of short forms is mostly English.
- **A shared email does not join people.** Limit: the same first name under one email is a question, because it can be a new surname.
- **A late cancellation is a question.** Within a day of a second registration it counts as tidying up. Limit: an export without dates raises more questions.
- **An answer belongs to its facts.** An answer about who is coming is kept with the statuses and dates it was given for. When those change, the page asks again. Limit: "One person" and "Two people" are kept by confirmation number and stay.
- **A short export stops the run.** When more than 3 printed badges, and more than a tenth of them, are missing, nothing is pulled. Limit: a smaller gap is shown as single questions.

![Badges to reprint, old beside new, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attendee-print-reconcile/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Export, client's list, print file] --> R[read.ts: headings, names, dates]
  R --> M[match.ts: same person?]
  M --> P[plan.ts: print, reprint, pull, ask]
  Q[Answers and house rules] --> P
  P --> X[excel.ts: workbook]
  P -->|marked as printed| F
  S[FastAPI] -->|page only| F
```

## Stack

| Layer | Choice |
|---|---|
| Rules and screen | TypeScript, React 18, Vite |
| Excel files | `read-excel-file` and `write-excel-file`, in the browser |
| Server | Python 3.11, FastAPI, for the page and `/health` |
| Tests | Vitest and pytest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/attendee-print-reconcile
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn badgerun.main:app --port 8080
```

## Technical details

- **Privacy:** files are read in the browser tab. The server has no address that takes a file, and the page's security policy only lets it talk to its own server. The tab keeps the work in `sessionStorage` until it is closed.
- **Reading:** headings may stand under a report title, in one of the first 15 rows. Slash dates are read month first. Accents broken by a wrong import are repaired, and a name typed in one case gets its capitals back.
- **Limits:** 5000 rows and 5 MB a file. A test fails when three files that long take over 10 seconds. Only the first sheet of a workbook is read.
- **Tests:** the piles for the sample event were listed by hand. Another feeds 150 random mixes of rows through the rules: each row lands in one place, and a finished run leaves nothing to print or pull unless it raises a new question.
- **Not included:** a connection to a registration platform, badge layout and printing, session lists, and sign-in.
