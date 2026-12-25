# Deposition Errata Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deposition-errata-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1?logo=postgresql&logoColor=white)](https://pglite.dev/)

A deposition is a witness's spoken testimony, written down line by line. Afterwards the witness may ask for corrections.
Fixing a spelling slip is harmless. Changing "4:30" to "2:30" is not.
This app sorts the two, lets an attorney decide, and keeps the original words.

**Live demo: [deposition-errata-desk.demo.tanglement.ai](https://deposition-errata-desk.demo.tanglement.ai)**

All people, cases and transcripts are invented.

![The transcript with a change waiting on one line, next to the attorney's list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deposition-errata-desk/docs/main.webp)

## Try it

1. Press **Reset demo data**, because visitors share it. Click line 15:1, correct the misspelled "recieved" and press **File this change**. It is filed as a typo.
2. Click line 14:4 and change 4:30 to 2:30. Press **File this change** without a reason: it is refused. Write a reason and file it again. It is now filed as substantive, which means it changes the meaning.
3. Press **Certify transcript**. It is refused, and the message names the two lines that still wait.
4. Under **Attorney: decide**, press **Accept** for the typo and **Reject** for the other. The accepted line shows the old words struck through beside the new ones.
5. Press **Certify transcript** again. Now try to change another line: it is refused, because the transcript is locked.

## What it does

| Part | What it does |
|---|---|
| Transcript | Shows each line with its page and number, and marks a line with a change waiting |
| Witness: ask for a change | Files new wording with a reason |
| Attorney: decide | Accepts or rejects each change, then certifies the transcript |
| Audit trail | Lists what was submitted, accepted, rejected and certified |

A second transcript has a review window that is already closed, so new changes to it are refused.

## Why it is built this way

- **The original words stay.** A change is stored beside the line, and the server supplies the original text itself. A line can collect more than one accepted change over time. The transcript then shows the first one.
- **A change of meaning needs a reason.** The database refuses it without at least ten characters. It does not judge the reason: ten times the letter x was accepted.
- **Typo or meaning is decided by simple rules.** A changed number, an added or removed "not", or many changed words count as meaning. One swapped word can slip through: "desk" changed to "dock" was filed as a typo. That is why a person decides in the end.
- **One change waits per line.** A second one is refused until the first is decided. The database enforces this, so six requests sent together still left one waiting.
- **Certifying locks the transcript.** It needs a decision on each open change first. After that the database blocks new changes. The app has no button to reopen it. The demo reset and a restart bring back the sample data, uncertified.

![A certified transcript with one accepted change shown beside the original words](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deposition-errata-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[Fastify API]
  A --> D[Desk: file, decide, certify]
  D --> K[Typo or meaning rules]
  D --> S[(PostgreSQL in process)]
  S --> R[Reason check, one waiting change per line, lock after certifying]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node 22, Fastify |
| Screen | React 18, bundled with esbuild |
| Database | PostgreSQL through PGlite, inside the server process |
| Tests | The Node test runner, on the same kind of database |

## Run it

Needs Node 22. No database server is needed.

```bash
npm install
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Where the rules live:** `src/schema.ts` has the tables, the checks and the lock. `src/classify.ts` has the typo rule. `src/store.ts` files, decides and certifies.
- **Typo rule:** if fewer than three quarters of the words stay the same, the change counts as meaning.
- **Lock:** the database blocks new changes after certifying. Late decisions are blocked by the server code.
- **Privacy:** there is no sign-in, and one visitor can act as both witness and attorney. Do not enter real testimony.
- **Limits:** visitors share the data, and it resets on restart.
- **Tests:** they cover the typo rule, the kept original, the reason, one waiting change, the closed window, a missing line, the lock and the web routes.
- **Not included:** sign-in and roles, uploading a transcript, exporting a signed errata sheet and stored files.
