# PR review and mentoring desk

A small full-stack app: a React front end on a Node.js API. You paste a pull request diff, the API reviews it, and a senior engineer answers each serious finding with a mentoring comment. Approval is refused until every blocker and major finding has been answered. The decision is then written down as a short design record linked to the review.

Live demo: https://pr-review-mentoring-desk-demo.tanglement.dev

## Try it (about 3 minutes)

1. Click **Load: Add session reminder endpoint** (a junior engineer's change with real problems), then **Run review**.
2. Click **Approve** straight away. The API answers 409 and lists the findings still open.
3. Write a comment on each blocker and major finding (say why, not only what). Short comments are rejected with a 400 that names the field.
4. Click **Approve** again. It now succeeds.
5. Edit the design record that appears (context, decision, alternatives, consequences) and **Save and accept**.
6. Load the second sample to see a clean change: no findings.

## What it shows

- A React front end and a Node.js back end that share one contract.
- API design: validation that names the failing field, 409 for a business-rule refusal, 404 and malformed-JSON handling, an OpenAPI summary at `/api/openapi.json`, and a pull-request webhook endpoint for integrating a source host.
- Review as teaching: each finding carries the reason and a suggested fix, and the rule that blocks approval makes the reviewer explain.
- Decisions written down: design records are validated, accepted and linked to the review that prompted them.

## Run it

    npm install
    npm test
    npm run build && npm start      # http://localhost:8080
    npm run dev:web                 # Vite dev server, proxies /api to :8080

## Technical details

- Server: Express 4, ES modules, in-memory store (resets on restart; no database).
- Review rules (`server/analyzer.js`): parse the unified diff, check only added lines, report file and line. Rules: SQL built by concatenation, credential in source, sensitive data in logs, unvalidated request body, promise without catch, leftover console output, no test in the change. Deterministic regex checks; they are a teaching aid, not a replacement for a human reviewer.
- Endpoints: `POST /api/reviews`, `GET /api/reviews[/:id]`, `POST /api/reviews/:id/comments`, `POST /api/reviews/:id/decision`, `POST /api/webhooks/pull-request`, `POST|GET /api/design-docs`, `POST /api/design-docs/:id/accept`, `GET /health`.
- Tests: `node --test` (8 tests) cover diff parsing, every rule, the approval gate, validation errors, the webhook and the design-record flow.
- Container: multi-stage Node 20 Alpine, listens on `$PORT`, small memory.
- The sample data is invented.
