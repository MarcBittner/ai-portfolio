# Red-team finding review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://redteam-finding-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An AI red team reports more findings than engineers can sort. This desk replays each one
against a small payments API, marks the ones that do not work as false positives, grades the rest and writes
a ticket an engineer can act on.

**Live demo: [redteam-finding-review-desk.demo.tanglement.ai](https://redteam-finding-review-desk.demo.tanglement.ai)**

All names and money are invented. The API has flaws planted on purpose and runs in memory.

![The finding inbox with a confirmed finding open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redteam-finding-review-desk/docs/main.webp)

## Try it

1. Press the card for **RT-102**, which the red team graded low. The replay sends a negative amount and the sender's balance goes up. It is graded critical, with a ticket and fixed code.
2. Press **RT-106**, graded critical SQL injection. The replayed payloads return no other customer's data, so it is marked a false positive with the reason.
3. Press **RT-104**, a login code with no rate limit. The replay takes over an account, and the ticket adds an edge rule as a second layer.
4. Under the merge checks, press **The quick patch**. The merge is still blocked. Press **With the fixes** and it is allowed.
5. With a finding open, press **Draft it with the model**. The page shows the message and who wrote it, unless the model limit is reached.

## What it does

| Part | What it does |
|---|---|
| Inbox | The eight findings with the red team's severity |
| Finding detail | Verdict, replay log and code, plus score, fixed code and ticket for a confirmed finding |
| PR gate | Replays the attacks against today's code, a quick patch or the fixes |
| Grading the grader | The red team's severity beside the replayed one |

## How the AI is kept honest

- **A finding is replayed before it is graded.** A script runs the attack. For seven of the eight findings a normal request runs beside it as a control. The scripts for the eight findings are written by hand.
- **Severity comes from points, not the red team's grade.** The replay gives points for money moved, data crossed between customers or accounts taken. More are added for the sign-in each finding is listed as needing, and for being scripted. Nine points or more is critical, seven or more high.
- **The gate uses the same replay.** A check passes when the attack fails and the normal request, where there is one, still works. It runs on three bundled versions of the handlers, not on a real pull request.
- **The model only words the message.** The verdict, grade and ticket come from code. A draft is checked for figures and for certain phrases against the verdict, and a failed one is replaced by a template, with the rejected draft shown below. The check is loose: wrong numbers and muddled drafts can get through.

![The merge checks blocking the quick patch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redteam-finding-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> R[Review code]
  R --> P[Replay scripts]
  P --> T[Flawed API in memory]
  S -->|on request| M[Model gateway]
  M --> C[Draft check]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node, run directly, with no runtime dependencies |
| Page | One HTML file |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, or a template |
| Tests | Node's built-in test runner |

## Run it

Needs Node 22.18 or a later 22 release.

```bash
npm install
npm run typecheck
npm test
npm start    # http://127.0.0.1:8080
```

## Technical details

- **Edge rules:** the tickets for the login code and the deposit webhook carry a cloud firewall rule as text. The rules are not applied or checked against a cloud project.
- **Model limit:** 20 drafts a minute for the whole server.
- **Ticket:** it holds the route, who can do it, the replay log, the line in the source, the fix and a done-when.
- **Limits:** the desk does not read a real codebase or invent new attacks. Nothing is saved.
