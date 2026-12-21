# Integration delivery sprint board

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Node 22](https://img.shields.io/badge/node-22-339933.svg)](https://nodejs.org)
[![React 18](https://img.shields.io/badge/react-18-61dafb.svg)](https://react.dev)

A technical lead's working view of one integration that four teams must land together: is the initiative ready to start, are the developers' changes getting useful coaching, and can each card get from design to deployment inside one sprint. Node.js API, React and Redux front end.

**Live demo:** https://integration-delivery-sprint-board-demo.tanglement.ai (all data is made up)

## What it shows

- **Leading across groups.** Every team needs one named owner and every dependency needs an agreed interface contract. A circular dependency blocks, a dependency blocked for more than 3 days escalates, and an owner nobody recorded asks for information instead of guessing.
- **Mentoring.** A pull request is reviewed against a short team checklist (unhandled `fetch`, array index as React key, writing to the DOM directly, `any`, leftover `console.log`, mutating state). Each note says what breaks and how to fix it; the summary tells the reviewer what to ask the author first.
- **Owning delivery in a sprint.** A board runs design, build, test, staging, deployed. A card moves one stage at a time and each gate checks evidence: a contract before build, passing tests before staging, a monitoring alert and a rollback step before deploy. Sprint load is compared with capacity.

## Try it (about 3 minutes)

1. Initiative tab: press "Run the readiness check" (pass). Press "Remove a contract" and run again (block). Press "Forget an owner" (needs-info).
2. Mentoring tab: press "Review this change" and read the notes, must-fix first.
3. Delivery tab: move INT-5 to build (refused: no contract). Tick "contract" and move it again. Try INT-4 to deployed (refused: no alert, no rollback).

## Why it is built this way

- Code decides, with plain rules and no model call, so the same input always gives the same answer.
- A refusal always lists every missing item, not just the first.
- The server owns the rules; the Redux store only holds what the server returned.

## Technical details

- Node 22, no runtime dependencies on the server (`node:http`). React 18, Redux Toolkit and react-redux, bundled with esbuild. TypeScript throughout.
- Endpoints: `GET /health`, `GET /api/initiative`, `POST /api/initiative/check`, `GET /api/review/sample`, `POST /api/review`, `GET /api/board`, `POST /api/board/:id/move`, `POST /api/board/:id/fact`, `POST /api/board/reset`.
- The board is in memory and shared by visitors; "Reset sprint" restores it.
- Run: `npm ci && npm run build && npm start`. Tests: `npm test` (node:test).
