# Therapy session note to claim

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

After a therapy session, a technician writes a rough, timed note. Someone has to turn it
into a claim: which lines can be billed, how many units, and whether the child's insurance
still has units left. This app does that step and asks staff to confirm.

This project has no hosted demo; run it on your own machine. Children, providers, limits
and rates are all invented.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aba-session-note-claim-desk/docs/main.webp)

## Try it

1. Keep **Technician day, messy notes, near the limit** and press **Build claim**. Rules code three lines and hold two.
2. Choose a code for each held line. With a model set up, **Ask the model to code the held lines** proposes them first.
3. Read the units table from **Build claim**: only 12 direct units are left, so the rest are denied with the reason.
4. Press **Confirm and submit**, then press it again. The second press is reported as already submitted.
5. Choose **Two lines claim the same hour** and press **Build claim**. Submitting is blocked.

## What it does

| Part | What it does |
|---|---|
| Session note | Sample notes in an editable box, one timed line each |
| Claim table | Each line with its minutes, code and why |
| Units by code | Units, authorized, denied and amount for each code |
| Authorization left per child | What each child has used of each limit |
| Evaluation table | Three ways to code lines, scored on labelled examples, with a gate |

## How the AI is kept honest

- **The model proposes codes and nothing else.** It is asked for one code for one held line. Units, credentials, limits and amounts are worked out in code.
- **A proposal needs confirmation.** The server rejects a submitted code that differs from the rules unless it is marked confirmed. One press of **Confirm and submit** confirms all of them at once.
- **A model answer is checked.** Code takes the first code, or the word none, from the reply. It rejects one outside the candidates when the rules found two kinds of time. A wrong but allowed code passes.
- **Overlapping times block submission.** The server refuses lines that overlap within one note. It does not compare them with claims already submitted.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aba-session-note-claim-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> P[Note parser]
  P --> R[Phrase rules]
  R -->|held lines, on request| M[Model gateway]
  R --> A[Units and limits]
  M --> A
  A --> L[In-memory ledger]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 20, built-in HTTP server |
| Page | Plain HTML and JavaScript |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, or none |
| Tests | Node's built-in test runner |

## Run it

Use Node 20. The test command fails on Node 22.

```bash
npm ci
npm test
npm run eval
npm run build
npm start    # http://localhost:8080
```

## Technical details

- **Units:** minutes are summed for each code over the note, then 15 minutes make a unit and a remainder of 8 or more adds one.
- **Credentials:** a technician can bill direct therapy only.
- **Evaluation:** 33 labelled lines. The gate blocks a version that codes a line wrong, sends over 30 percent to staff, or gets fewer right than the current one.
- **Without a model:** the model button is off and you pick codes by hand.
- **State:** each page load has its own ledger, held in memory only.
- **Limits:** a note holds at most 40 lines, and the rules look for fixed words, in any order.
