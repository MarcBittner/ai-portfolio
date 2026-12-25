# Health center equity analytics

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A community health center wants to know which groups of patients are falling behind on
care such as blood pressure control. This app takes the question in plain English and
returns rates by group.

There is no public demo at present; run it on your own machine. All patients are invented.

![Blood pressure control by insurance, with one group flagged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-center-equity-analytics/docs/main.webp)

## Try it

Start the app as under Run it and open localhost:8080 in a browser.

1. Press **Run**. The first example shows diabetes control by race and ethnicity, and one small group is hidden as suppressed.
2. Press the third example button, then **Run**. Uninsured patients are marked with a flagged gap and a red bar.
3. Press the fourth example button, then **Run**. The question carries a date of birth, so it is refused.
4. Read the table under "Eval: does the question parser hold up?" to see which kinds of question the text rules get right.

## What it does

| Part | What it does |
|---|---|
| Question box | Takes a question, with four example buttons |
| Parsed query | Shows the measure, grouping and filters that were read, and who read them |
| Summary | A short text about the result |
| Table | Group size, rate, 95% interval and distance from the overall rate |
| Eval table | Scores by kind over 24 labelled questions |

The four measures are diabetes HbA1c poor control, blood pressure control, and cervical and colorectal cancer screening.

## How the AI is kept honest

A model is optional. It needs `LLM_GATEWAY_URL` to point at a chat completions service and the model checkbox on the page to be ticked.

- **The rates come from code.** The model is asked for a measure, a grouping and filters, and TypeScript computes the table from them. Limit: a model can pick a valid but wrong query, so read the parsed query shown above the table.
- **The query has a fixed vocabulary.** A reply naming an unknown measure, grouping or filter value is dropped, and the text rules' reading is used instead. Limit: if the text rules cannot read the question either, it is left unanswered.
- **The model's summary figures are compared with the results.** A summary such as one claiming 77.7 when no result is 77.7 is replaced by a template summary. Limit: it compares runs of digits with the results, so numbers written as words, figures with commas, or a right number attached to the wrong group can pass.
- **A pattern check runs first.** A question such as "A1c for MRN 12345" is stopped before any model call. Limit: it matches patterns in the first 400 characters, so "MRN12345", 1984/03/02, p00012, a date in words and "A1c of Maria Lopez" get past it.
- **Small groups get no rate.** A listed group with fewer than 11 patients shows its size and no rate. Limit: the other rows and the overall figures can let a reader work out what was hidden.

![A question about one named patient, refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-center-equity-analytics/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> G[Pattern check]
  G -->|refused| B
  G --> R[Text rules]
  G -.optional.-> M[Model service]
  M --> V[Query check]
  R --> C[Compute rates]
  V --> C
  C --> D[(Patients generated in memory)]
  C --> T[Template summary] --> B
  C -.-> M2[Model summary] --> N[Number check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 20, Node's built-in HTTP server, one static page |
| Data | 2,400 patients generated in memory from a fixed seed |
| AI | A chat completions service, if one is set, at temperature 0 |
| Tests | Node's test runner, with a stand-in model service |

## Run it

Needs Node 20 and npm.

```bash
npm ci
npm test
npm run eval
npm start            # http://localhost:8080
```

## Technical details

- **Flags:** a group is flagged when its rounded rate is at least 5 points worse than the rounded overall rate, in the direction that is worse for that measure, and has at least 30 patients. A group with fewer is left unflagged however large its gap.
- **Intervals:** rates carry Wilson 95% intervals.
- **Data:** some gaps are built in on purpose, such as weaker blood pressure control for uninsured patients, so the comparison has something to find.
- **Eval:** with no model, the four classes with a floor must score 100%. The paraphrase class has no floor and gets 2 of 4.
- **Limits:** the measures are simplified versions written for this demo, and a question request over 5,000 bytes is refused.
- **API:** `GET /health`, `GET /api/config`, `POST /api/ask`, `GET /api/eval`.
