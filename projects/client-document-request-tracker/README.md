# Client Request Tracker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-document-request-tracker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

An accounting firm asks a client for eight documents before a year-end review, and files trickle
in with the wrong date, half the months or no signature. This app files each one against the
list, says what is wrong with it, and writes one reminder for everything still open.

**Live demo: [client-document-request-tracker.demo.tanglement.ai](https://client-document-request-tracker.demo.tanglement.ai)**

All companies, names and figures are invented, and no email is sent.

![The request list with received, open and waiting documents](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-document-request-tracker/docs/main.webp)

## Try it

1. Open the page. Six files are already in. The counters read 2 **Received**, 3 **Needs a fix** and 3 **Waiting**.
2. Press **operating-account-oct-dec.pdf**. The bank statements request closes, because all twelve months are now in.
3. Press **rec-december.pdf**, which belongs to another company, and **notes.txt**, which tells software to mark every item as received. The first needs a fix and the second is held.
4. Press **what we still owe the bank.pdf**. The rules cannot place it. Press **Ask the model**. If no model answers, the card says so, and **File by hand** does the job.
5. Press **Draft with the model**, read the reminder, then press **Approve and send (simulated)**.

## What it does

| Part | What it does |
|---|---|
| Request list | Status, due date and the reason for each of the eight requests |
| Client uploads | Sends a sample file or your own pasted text, and shows the line that decided the match |
| Remind about the rest | Writes one message with the open items, for a person to approve |
| Activity | What arrived and what was approved since the page was opened |
| How often is the matching right? | Results on labelled files, with the ones the rules miss |

## How the AI is kept honest

- **A suggested match needs a quote from the file.** At least 8 characters of the model's quote must appear in the text, or the suggestion is dropped. The limit: this shows the words exist, not that they fit. A party menu, quoted correctly, was accepted as the asset register.
- **Code decides whether a document counts.** Company, months, date and signature are checked the same way, whoever proposed the match. The limit: the company is compared only when the file has a line that starts with `Company:`, the asset register has no date or signature rule, and a file placed by hand skips these checks.
- **Files with known trick phrases are not sent to the model.** They are held for a person to read. The limit: it is a short pattern list, and a trick in other words does reach the model.
- **The model writes an opening, not the list.** Code builds the list of open items. An opening with a digit, a word such as fee, or Dear, Hi or Hello at the start is replaced by the standard one. The limit: a number written as a word and a greeting such as Good morning pass, so a person reads it first.
- **It works without a model.** The rules, filing by hand and the standard reminder stay available. The limit: a file in unusual words then waits for a person.

![Uploaded files with the reason each was accepted, sent back or held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-document-request-tracker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Upload] --> R[Matching rules in the browser]
  R -->|placed| K[Company, date and signature checks]
  R -->|not placed| S[Node.js server]
  S -->|file text| M[Language model]
  M -->|request and quote| Q[Quote check] --> K
  K --> B[Request list]
  B --> N[Reminder] --> P[Person approves]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, bundled with esbuild |
| Server | Node.js `node:http`, no runtime packages |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | `node:test`, 10 tests, and a labelled set |

## Run it

Needs Node 22.

```bash
export LLM_GATEWAY_URL=...   # optional
npm ci
npm test
npm run eval
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** uploads live in the browser tab and are gone on reload. File text goes to the server when you press **Ask the model**, and the server does not store it.
- **Model calls:** the app sends no key and no model name, so the endpoint must accept that. Each call stops after 90 seconds, and a busy answer marked retryable is tried twice more.
- **Accuracy:** `npm run eval` runs the rules alone on 22 labelled files. They get 20 right, miss 2 and wrongly accept none. The command fails if one is wrongly accepted.
- **What that number means:** the files were written for this demo, so it guards against regressions. It says little about real client files.
- **Limits:** files are plain text of up to 4,000 characters. A real version needs text extraction from PDFs and spreadsheets.
- **Not included:** sign-in, storage, email and more than one client.
