# Spec Sheet Extraction Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://spec-sheet-extraction-eval-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 20](https://img.shields.io/badge/Node-20-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A distributor of lab supplies gets product sheets that all say the same things in different
words. This app pulls set fields out of them, asks an AI model for some of what simple rules
miss, and scores the results against answers labelled by hand.

**Live demo: [spec-sheet-extraction-eval-lab.demo.tanglement.ai](https://spec-sheet-extraction-eval-lab.demo.tanglement.ai)**

All sheets and records are invented.

![A sheet with the fields the rules found highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spec-sheet-extraction-eval-lab/docs/main.webp)

## Try it

1. On **Extract**, the page opens on a trypsin sheet. Press **Run rules only**. Highlights show what the rules found. Storage temperature is missing because the sheet says it in words.
2. Press **+ model for leftovers**. The page names the model tier that answered.
3. Press **Simulate a wrong model answer**. An invented 99 bar quote is rejected because it is not in the sheet.
4. On **Eval and PR gate**, press **PR: add unit conversion and ranges**: it passes. Press **PR: loosen the rules**: it is blocked, with CAS and purity among the failed checks.
5. Open **Match across feeds**. Seven records are merged, three go to review and one has no match.

## Screens

| Screen | What it does |
|---|---|
| Extract | Runs the rules on a sheet or pasted text; the model button works on listed sheets |
| Eval and PR gate | Scores each rule version per field and passes or blocks a change |
| Match across feeds | Matches the same chemicals listed by two suppliers |

![The gate blocking a loosened rule change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spec-sheet-extraction-eval-lab/docs/after.webp)

## How the AI is kept honest

- **The model is asked only for fields the rules left empty.** A field counts when the sheet has its cue word, and it is not asked for CAS numbers or hazard codes. The limit: a field with no cue word is not asked for.
- **A model answer is kept only if its quote is in the sheet.** The limit: the check cannot tell whether the quote is about that field.
- **The gate compares two rule versions field by field.** The limit: it scores rules only, on 20 invented sheets, and `npm run eval` compares a version with itself by default.
- **A record without a valid CAS number on both sides is not merged automatically.** Its score is capped below the merge line. The limit: a person still has to work the review list, which the app only shows.

## Architecture

```mermaid
flowchart LR
  S[Sheet text] --> R[Rules]
  R --> F[Fields]
  R -->|leftovers| M[Model gateway]
  M --> V[Quote and number check]
  V --> F
  R --> E[Eval and gate]
  A[Two supplier feeds] --> X[Matcher]
```

## Stack

| Part | Used |
|---|---|
| Server | Node 20 HTTP server in TypeScript, no runtime dependencies |
| Page | One HTML file |
| Model | A chat gateway set by `LLM_GATEWAY_URL` |
| Tests | Node test runner |

## Run it

You need Node 20.

```sh
cd projects/spec-sheet-extraction-eval-lab
npm ci
npm test
npm run eval
npm run build
npm start
```

Then open http://localhost:8080. The model button needs `LLM_GATEWAY_URL` to be set. The rest works without it.

## Technical details

- **Rules:** three versions. the third is loosened on purpose.
- **Model path:** if the call fails, the rules result stands and the page shows an error.
- **Privacy:** pasted text is cut at 4000 characters and very large requests are refused. When a model call is needed, the whole sheet text goes to the gateway.
- **Tests:** CAS checksums, unit conversion, the model check, the gate and matching.
- **Not included:** PDF or table parsing, languages other than English, a database. The scores describe this small set, not a real catalog.
