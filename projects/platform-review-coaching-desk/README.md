# Platform Review and Coaching Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-review-coaching-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A team lead has to hold the same standard across risky changes and explain each call
so the engineer can act on it. This app checks a change against written rules, drafts
the feedback, and ranks what the team should fix next.

**Live demo: [platform-review-coaching-desk-demo.tanglement.dev](https://platform-review-coaching-desk-demo.tanglement.dev)**

All changes, engineers and numbers are invented.

![A blocked infrastructure change with risky lines marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-review-coaching-desk/docs/main.webp)

## Try it

1. Press **PR-412**. It opens a port to the whole internet and turns off deletion protection. The verdict reads Block and both lines are marked.
2. Under the first finding, open "Mateo asks for an exception" and press **Grant waiver**. It is refused, because this rule cannot be waived.
3. Under **2. Coaching note**, press **Try a vague note**, then **Send note**. The page lists what is wrong with the note.
4. Press **PR-418**, **PR-425** and **PR-433** to see a pipeline, a database change and an approved change.
5. Scroll to **3. Platform health and next quarter** for the signals and the ranked roadmap.

## What it does

| Part | What it does |
|---|---|
| Review queue | Six sample changes, each with a verdict: Block, Changes needed or Approve |
| Review your own snippet | Applies the rules to lines you paste, chosen by the file path |
| Coaching note | A drafted note per change that you can edit and check |
| Platform health and next quarter | Signals against targets, and initiatives ranked by a score |
| Team growth | Each engineer's goal and the themes found in their changes |
| The written standard | The list of rules, their level and whether a waiver is allowed |

## Why it is built this way

- **The standard is code.** Thirteen rules cover Terraform, Kubernetes, pipelines, database migrations and application code. Each rule is a line pattern or a missing-line check, so it can miss the same mistake written another way. It reports only the first matching line.
- **Security rules take no waiver.** Four rules refuse one: open network access, wildcard permissions, long-lived cloud keys in a pipeline and SQL built from input. The refusal holds only for what those patterns match.
- **A waiver needs a reason, an owner and an end.** The reason must be at least 30 characters and the length 1 to 30 days. Nothing counts the days down, and a waiver lasts only while the page stays open.
- **A note is checked before it is accepted.** It must be at least 60 characters, name the line of each open finding, and avoid a short list of blaming phrases. It does not judge whether the advice is right.
- **The note suggests a growth task.** For the sample engineers, the draft adds a task tied to one theme found in their sample changes.

![A refused vague note with the reasons listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-review-coaching-desk/docs/after.webp)

The verdict follows from the open findings. A blocker gives Block. Only major findings give Changes needed. No open finding gives Approve. A waived finding still shows on the page, with its owner and reason.

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| S[Node HTTP server]
  S --> H[Request handler]
  H --> R[Rules and checks]
  H --> D[Sample changes and signals]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | Node's built-in `node:http` |
| Front end | React 18 built with Vite |
| Storage | None, samples are in the code |
| Model | None |
| Tests | Node's built-in test runner |

## Run it

Needs Node.js (the Dockerfile uses 22).

```bash
cd projects/platform-review-coaching-desk
npm ci
npm test
npm run build
npm start
```

Then open port 8080 on your machine in a browser.

## Technical details

- **Files:** `src/standard.ts` holds the rules. `src/review.ts` holds findings, waivers and note checks. `src/health.ts` holds the signals and the roadmap score.
- **Score:** three points per incident plus one per matching finding, divided by the effort in weeks.
- **State:** the server keeps none. The page sends its waivers with each review and each note, and the server checks them again.
- **Sending:** accepting a note shows a message and nothing is sent anywhere.
- **Privacy:** there are no accounts, and pasted lines are reviewed and not saved.
- **Limits:** an API request over 20000 characters is rejected. There is no login.
- **Not included:** a connection to a repository or cloud account, and a parser for infrastructure plans.
