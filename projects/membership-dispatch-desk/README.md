# membership-dispatch-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178c6.svg)](https://www.typescriptlang.org)
[![React](https://img.shields.io/badge/React-18-61dafb.svg)](https://react.dev)
[![Docker](https://img.shields.io/badge/Docker-multi--stage-2496ed.svg)](https://www.docker.com)

A small dispatch tool for a home-repair membership. Members ask for a repair, dispatchers scope and assign it, handymen do it. The rules that keep a growing operation honest are code, not habit: every job has one owner, a vague request waits for scoping instead of being guessed at, a job longer than a standard visit needs an ops lead, a handyman is capped at three active jobs, and only the owner can start or close a job (with a completion note).

**Live:** https://membership-dispatch-desk-demo.tanglement.ai

All data is invented. State lives in memory and resets when the service restarts.

## Try it (about 3 minutes)

1. Press **Run step 1** in "Guided path": a member files a vague request. It is held as *needs scoping*.
2. Step 2: a dispatcher tries to assign the 6-hour deck job and is refused (422): beyond a standard visit.
3. Step 3: the faucet job goes to Hank, who then has three active jobs. Step 4: one more job for Hank is refused (409).
4. Step 5: another handyman tries to close Hank's painting job and is refused (403). Step 6: Hank closes it with a note.
5. Look at **Request trace** at the bottom: every call, who made it, and the reason for each refusal. Then switch people with the sign-in buttons and try the rules yourself.

## What it shows

- **React front end:** one screen with sign-in, a filtered job list, an intake form and a trace panel, built from a small set of reusable components (`web/ui.tsx`).
- **TypeScript REST API:** `GET/POST /api/jobs`, `GET /api/jobs/:id`, `POST /api/jobs/:id/transition`, `POST /api/token`, `GET /api/trace`, `GET /api/meta`. Input is validated and errors carry a plain reason.
- **Ownership as a rule:** the whole decision table is one function, `mayMove` in `src/jobs.ts`, with a test for each rule in `test/api.test.ts`.
- **Safe retries:** job intake is idempotent, so a double tap on a phone cannot create a second visit.
- **Repeatable demo:** "Reset demo data" (or guided step 1) restores the seed jobs, so every visitor starts from the same state.
- **Debuggable:** every call lands in the trace with user, status, time and refusal reason.

## Technical details

- TypeScript, no runtime dependencies. `src/router.ts` is a pure `handle(request) -> response`; `src/app.ts` adapts it to `node:http`.
- Sign-in: bearer tokens signed with HMAC-SHA256, 15-minute life, role claims. Replacing `verify()` in `src/auth.ts` is the seam for a real identity provider.
- Build: `npm run typecheck && npm test && npm run build` (esbuild bundles the React app). Run: `npm start`, port from `PORT`, health at `/health`. The Dockerfile is multi-stage and runs typecheck and tests before it builds the image.
- Not included: a database (the repository is a `Map`; the natural next step is PostgreSQL behind the same functions), mobile client, notifications.
