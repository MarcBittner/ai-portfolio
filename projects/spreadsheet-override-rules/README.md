# Spreadsheet override rules

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://spreadsheet-override-rules-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

When a team spreadsheet is replaced by an app, developers copy the formulas. The rules people only
ever typed over the formulas get lost. This app finds those rules in the real workbook and runs
every past row through them before the first user sees the new app.

**Live demo: [spreadsheet-override-rules-demo.tanglement.dev](https://spreadsheet-override-rules-demo.tanglement.dev)**

The machine shop, its customers and all prices are invented.

![A quote sheet where 82 of 184 rows differ from their own formulas](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spreadsheet-override-rules/docs/screenshot.png)

## Try it

1. Look at the yellow cells. Someone typed over the formula there. Press **Add the clear rules** at the top, and the count goes from 102 to 160 of 184 rows.
2. The rush charge does not fit row 107. Follow its link to read why, then press **Make it a rule**. **Not a rule** puts a suggestion aside and says so on the rule sheet.
3. The last suggestion has two readings: price from 50,000 or cost from 35,000. The past rows cannot tell them apart. Pick one, and 180 of 184 rows match.
4. Four cells are left. One price has a digit missing. Mark each one **A mistake** or **Right, only once**.
5. Three questions are left, because those rules never met in a past quote. Under **Try the new app**, set **Ship to** to Mexico and **Rush** to Yes, then press **Work it out**. Press **Both count** to record the answer as a rule.

Or press **Use your own workbook** and load an `.xlsx` file with a formula column.

## What it does

| Part | What it does |
|---|---|
| Sheet | Shows each typed-over cell next to what its formula gives |
| Suggestions | Rules that explain at least three rows, with the rows that speak against them |
| Rules in the new app | The rules in the order they apply, and a form to write your own |
| Questions | Pairs of rules that never met, with one button for each answer |
| Leftover cells | Cells no rule explains, with who typed them and the comment |
| Try the new app | A form built from the formulas and rules, with the reason for each result |
| Rule sheet | Text for the sheet's owner to sign, with open cells and open questions named |

## How the AI is kept honest

- **The search is plain code.** The suggestions on the first screen need no model. It looks for one or two conditions, so a habit that needs three stays in the leftovers.
- **A model may only propose.** It reads the comments and returns rules. Each one is run over all past rows. An idea that settles fewer than three rows is refused on screen. Without a model the page says so.
- **Formulas are proven before they are used.** The app must reproduce each untouched cell. A column it cannot reproduce is named and left out.
- **A limit is a guess, and it says so.** The page shows the two past values a limit lies between. The round number in between is only the likely one.
- **Silence is not a yes.** When two rules never met in the past rows, the app asks a person which one counts. It compares two rules at a time, and it does not see a habit nobody ever used.

![Three pairs of rules that never met, and a button for each answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spreadsheet-override-rules/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the work] --> A[FastAPI]
  A --> X[Workbook reader]
  X --> F[Formulas, checked on untouched cells]
  F --> S[Rule search]
  F --> P[Replay of all past rows]
  S --> P
  A -->|comments and open rows| M[Model behind LLM_GATEWAY_URL]
  M -->|proposed rules| P
  P --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, httpx |
| Front end | React 18, TypeScript, Vite |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn sheetrules.main:app --port 8080
```

## Technical details

- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT`.
- **Privacy:** the server stores no file. The work stays in the browser tab and is sent with each request. With a model connected, up to 40 open rows go to it when you press **Ask a model to read the comments**.
- **Workbooks:** one table with a row of column names, at most 2 MB and 3,000 rows. The reader knows common functions such as `IF`, `ROUND`, `SUM`, `VLOOKUP`, `XLOOKUP` and `INDEX`. It does not know macros.
- **Matching:** a typed number follows a rule when it is within half a percent, because people round.
- **Replay:** each column is judged with the kept values of the columns before it, so one odd price counts once.
- **Tests:** the replay is tested on a 12-row order sheet with two habits, worked out by hand.
- **Not included:** sign-in, a link to an ERP system, and the finished app itself. The result is a tested set of rules to build it from.
