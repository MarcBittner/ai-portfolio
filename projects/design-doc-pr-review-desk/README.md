# Design doc and pull request review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://design-doc-pr-review-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

A small team reviews code changes, and newer engineers often get "change this" with no
reason. This app shows a change next to the design note it says it builds, marks risky
lines, and gives the reason for each mark.

**Live demo: [design-doc-pr-review-desk-demo.tanglement.ai](https://design-doc-pr-review-desk-demo.tanglement.ai)**

The demo address currently forwards to this folder on GitHub, so run the app with the steps under Run it. The pull requests, people and design docs are invented.

![A pull request with its design doc, review findings and outlined lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-doc-pr-review-desk/docs/main.webp)

## Try it

1. The app opens on pull request #101, marked "request changes". You see its design doc, five findings and five outlined lines.
2. Press **Post as comment** on the first finding. The explanation appears under that line, and the list shows "1 comment".
3. Click #102 in the list. It has no design doc and no test file, so it is stopped on process.
4. Click #103. It has a design doc and a test file, and no rule matches, so it says "approve".
5. Press **Design docs**, then **Accept** on the draft. The app refuses because no decision is written.

## Screens

| Screen | What it does |
|---|---|
| Pull requests | The list with a verdict for each, and the description and diff of the one you pick, with its design doc decision and findings where it has them |
| Design docs | Each doc's context, decision, trade-offs and linked pull requests, with a button to accept a draft |

## Why it is built this way

- **A finding carries its reason.** Each of the five rules has a short message and a teaching note, and posting a finding puts that note on the line. Limit: the rules are text patterns on added lines. SQL joined with `+` passes, and so does a log call other than `console.log`.
- **Missing process stops a change.** A pull request gets "request changes" if it changes code with no test file, names no design doc, or adds more than 200 lines. Limit: the app checks that a doc is named. It does not compare the code with the decision.
- **A comment has to point at a line in the diff.** The API answers 400 to a file and line that the pull request does not show. Limit: removed and unchanged lines in the diff are accepted too.
- **An undecided draft with no pull request stays a draft.** Accepting is refused when no pull request is linked and the decision starts with "Not decided". Limit: a vague decision worded another way would pass.

![The Design docs screen refusing to accept an undecided draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-doc-pr-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React app in the browser] --> A[Express API]
  A --> R[Review rules in review.ts]
  A --> M[(Sample data in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | TypeScript and React 18, bundled with esbuild |
| Server | Express on Node 22 or newer |
| Data | Sample pull requests and design docs held in memory |
| Review | Rules in TypeScript that match text, no AI model |
| Tests | The Node test runner through `tsx` |

## Run it

Needs Node 22 or newer. From the repository root:

```bash
cd projects/design-doc-pr-review-desk
npm ci
npm run typecheck
npm test
npm run build
npm start
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

- **API:** `/api/prs`, `/api/prs/:id`, `/api/prs/:id/comments`, `/api/docs`, `/api/docs/:id/accept` and `/health`.
- **Shared state:** comments and doc status live in one server's memory. All visitors of that server see them, and a restart clears them.
- **No sign-in:** anyone who can reach the server can post a comment. A comment is cut to 600 characters, and a JSON body over 20 KiB is rejected.
- **No GitHub link:** the pull requests come from `src/data.ts`. Nothing is read from or written to a code host.
- **Data:** the diffs are a few lines each, and only #101 has lines that match a rule.
- **Tests:** they cover the findings on #101, the approve and request changes verdicts, comment checks, and the refusal to accept the draft. The screen has no browser test.
- **Not included:** AI review, user accounts, a database, or a way to add your own pull request.
