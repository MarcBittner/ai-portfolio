# First HRIS Load Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://first-hris-load-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A growing studio is putting in its first HR system. The staff records sit in an HR sheet, payroll, a contractor ledger and a login list, and they disagree. Load them wrongly and someone is paid twice, or not at all.
This app joins the four lists into one roster. It says which divisions can go in before the next pay day, and what to ask whom first.

**Live demo: [first-hris-load-desk-demo.tanglement.dev](https://first-hris-load-desk-demo.tanglement.dev)**

The studio, its people and all figures are invented.

![Four systems with four headcounts, and the load advice for each division](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-hris-load-desk/docs/screenshot.png)

## Try it

1. Read the top row. The HR sheet says 64 people, payroll 56, the contractor ledger 11, logins 68. The one roster is 63 to 68, until 13 questions are answered. Press a system to see who it misses.
2. The advice is to load 6 of 7 divisions, and Rigging waits. Change **Payroll officer has** from 120 to 150 minutes. All seven fit, with three people held out and paid by hand. Set it back to 120.
3. Open **Tessa Lindqvist: two pay figures** and press **Payroll: $82,000, full time**.
4. Press **Bring in Wednesday's payroll export**. Payroll now says $85,000, so your answer is open again and the card says why. Story was ready and is not any more, because payroll has ended one of its people.
5. Answer Tessa again, then press **Open the load file** and **Download load file**. The page shows the totals to check after the import.

## Screens

| Screen | What it does |
|---|---|
| Load decision | Headcount by system, advice for each division, the questions in order, and which broken process causes them |
| Rules | Which system wins for each field, when a person must be asked, and what the rules change in yearly pay |
| Exports | Paste, open or edit any of the five CSV files, with a note for each value that could not be read |
| Load file | Totals, the rows, and build instructions for the engineers who write the import |

## Why it is built this way

- **A name is not enough to join two people.** Rows join when two facts agree, such as surname and email, or name and start date. A name alone becomes a question. Two live rows in one system never become one person without an answer.
- **Pay is compared like for like.** Three days a week at $95,000 is $57,000 in payroll, and $100,800 is $90,000 with 12% super. Neither is a conflict. A real gap above $500 a year goes to a person.
- **An answer is tied to its evidence.** Each answer keeps the values it was given on. If a later export changes one, the question opens again and the minutes already used stay used.
- **The plan is a real trade-off.** The app weighs which divisions to finish, and whom to hold out, in the minutes people have. It loads the most people, then picks the least work. At most one in ten of a division may be held out.
- **Staff data stays in the browser.** All the work happens in the page. The server's content policy forbids the page to connect anywhere.

![An answer that opened again after a new payroll export](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-hris-load-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Five CSV files] --> R[Read and clean]
  R --> M[Join rows into people]
  M --> Q[Rules and open questions]
  A[Answers with their evidence] --> Q
  Q --> P[Division plan]
  P --> L[Load file and build instructions]
  S[FastAPI] -->|page files only| B[Browser runs all of the above]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI: the page files and `/health` |
| Storage | The browser tab's session storage |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm test && npm run build && cd ..
pip install -e '.[dev]'
pytest -q
uvicorn loaddesk.main:app --port 8080
```

## Technical details

- **Privacy:** nothing you paste is uploaded. Two visitors never see each other's work, and closing the tab removes it. A server restart loses nothing. **Reset sample data** starts again.
- **Dates:** day first, as in Australia. Spreadsheet day numbers are read. A date that only works month first is refused and noted.
- **Limits:** 2,000 rows a file. Above 40 people with questions, or 12 divisions, the plan is a good one, not a proven best, and the page says so when it had to skip combinations.
- **Tests:** the rules are tested on cases worked out by hand. The plan is compared with trying every combination on 300 random weeks.
- **Not included:** a connection to a real HR or payroll system, sign-in, shared work between people, contractor cost, tax and leave balances.
