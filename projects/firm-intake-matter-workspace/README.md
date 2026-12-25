# Law firm intake with a conflict check

[![Live demo](https://img.shields.io/badge/live_demo-on-brightgreen)](https://firm-intake-matter-workspace.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node](https://img.shields.io/badge/Node-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A law firm that takes a new client may already be acting for the other side. This app reads the client's
message, checks the firm's records, works out a filing date and drafts a letter for a partner to decide.

**Live demo: [firm-intake-matter-workspace.demo.tanglement.ai](https://firm-intake-matter-workspace.demo.tanglement.ai)**

All firms, people and matters are invented, and visitors share one copy.

![A conflict hit on a new intake](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firm-intake-matter-workspace/docs/main.webp)

## Try it

1. Keep the first user, a partner at the first firm. Press **Suing an existing client**, then **Analyze intake**. The draft shows a conflict hit on a current client.
2. Press the button that reads "Approve as partner". It is refused. Type a reason of 10 or more characters in the box beside it and press again. A matter opens and the audit trail records the reason.
3. Under **1. Sign in as**, choose the other firm and analyze the same message. That firm shows no conflict.
4. Press **Deadline is days away**, then **Analyze intake**. The date in this sample is fixed, so once the computed limit has passed the draft says so.
5. Choose the paralegal, analyze a message and try to approve it. The page says only a partner can.

## What it does

| Part | What it does |
|---|---|
| Sign in | Picks one of three demo users in two firms |
| Intake | Three sample messages or your own, read by a model when one answers, with keyword rules behind it |
| Review and decide | Shows the fields, conflicts, filing date and draft letter |
| Open matters | The matters of the signed in firm |
| Audit trail | Who analyzed and who approved, newest first |

## How the AI is kept honest

- **A failed model call falls back to the rules.** An error, a timeout or a reply without JSON leaves the keyword rules in charge and the screen says so. A readable reply with wrong values is accepted.
- **The model can change which names are checked.** Its client and adverse names replace the rules' names, so a wrong name can miss a conflict. A partner should read the names on screen.
- **Matching compares whole names.** Case, punctuation and endings such as LLC or Group are ignored, so a shortened or misspelled name is not found.
- **Approval is for partners.** A paralegal is refused, and a conflict needs a written reason of 10 characters or more. The demo lists its own sign in tokens, so this shows the rule and protects nothing.

![The approved intake and audit trail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firm-intake-matter-workspace/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] -->|bearer token| A[Node HTTP server]
  A -->|optional| M[Model gateway]
  A --> R[Keyword rules, conflict check, dates]
  A --> D[(SQLite in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node, `node:http` |
| Page | React, bundled with esbuild |
| Data | `node:sqlite` |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | The Node test runner |

## Run it

Tested with Node 22.24; `package.json` asks for 22.13 or newer. No keys and no database server. From this folder:

```bash
npm install
npm run typecheck && npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Firms:** data requests read the firm from the token. A test checks that another firm's matter returns status 404.
- **Privacy:** with a gateway set, the message is sent to it with the user id as `x-visitor-id`.
- **Limits:** a message takes 20 to 4000 characters and a request body over 16 KB is refused.
- **Filing dates:** the periods by matter type are made up for the demo and are not legal advice. A date is computed when the matter type and incident date are known.
- **Data:** held in memory and lost on restart.
- **Not included:** real sign in, email and document signing.
