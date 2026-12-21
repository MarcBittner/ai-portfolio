# Pay case desk

A small personnel-and-pay case system. Clerks open cases (a housing allowance change, a pay correction, a direct deposit change, retroactive pay); supervisors and security officers decide them under written rules. A React front end talks to a Node.js REST API, and the same API code also runs as an AWS Lambda handler.

## Try it (about 3 minutes)

1. Open the page and press the **Step 1** button in "Guided path". It signs in as a pay clerk and opens a case.
2. Press Step 2: the same request is sent again with the same `Idempotency-Key`. No second case appears.
3. Step 3: the clerk tries to move a case along and is refused. Look at the **Request trace** at the bottom: the 403 is listed with who asked and why it was refused.
4. Step 4: a supervisor tries to approve an 8,750 retroactive pay case. Amounts over 5,000 need security review, so it is refused (422). The supervisor then routes it to security.
5. Step 5: the security officer approves it. Switch people with the sign-in buttons and try the rules yourself: nobody can decide a case they opened, and direct deposit changes always go to security.

## What it shows

- **Front end:** React components (`web/ui.tsx` is a small reusable set: badge, card, field, button, notice) used by one screen with sign-in, a filtered case list, a form and a trace panel.
- **Node.js REST API:** `GET/POST /api/cases`, `GET /api/cases/:id`, `POST /api/cases/:id/transition`, `POST /api/token`, `GET /api/trace`. Input is validated, errors carry a plain reason.
- **Sign-in:** bearer tokens signed with HMAC-SHA256 and a 15-minute life, with group claims, in the same shape an identity provider such as Okta hands out. Swapping in a real provider means replacing `verify()` in `src/auth.ts` with a check against its published keys.
- **Design you can read:** the approval rules are one function (`mayTransition` in `src/cases.ts`) with a test for each rule. Case intake is idempotent, so a double click or a retry cannot create a duplicate.
- **Debuggable:** every call lands in the trace with user, status, time and refusal reason.

## Technical details

- TypeScript, no runtime dependencies. `src/router.ts` is a pure `handle(request) -> response`; `src/app.ts` adapts it to `node:http` and `src/lambda.ts` adapts it to an API Gateway HTTP API event (`handler`). Both are tested.
- State is in memory and resets on restart; the seed has four cases. The token secret is random per process unless `TOKEN_SECRET` is set.
- Build: `npm run typecheck && npm test && npm run build` (esbuild bundles the React app). Run: `npm start`, port from `PORT`, health at `/health`.
- Not included: a database, a real identity provider, the AWS deployment (Lambda and ECS). The handler is written so that a Lambda deploy needs only packaging.
