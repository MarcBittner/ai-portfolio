# Design doc and pull request review desk

A review tool for a small product team. Each pull request is shown next to the design doc it implements, and the review points out risky lines with the reason, so junior engineers learn from each comment instead of only being told "change this".

**Live demo:** https://design-doc-pr-review-desk-demo.tanglement.ai

## Try it (about 3 minutes)

1. **Open #101.** It is blocked. Four lines are outlined: a query built from request text, personal data in a log, an unchecked body and a TODO. The design doc it implements sits above the diff.
2. **Post a finding.** Press *Post as comment* on one finding. The explanation lands as a comment on that exact line.
3. **Open #102.** Clean code, but there is no design doc, so it is stopped on process.
4. **Open #103.** It has a schema check and a test, so it is approved.
5. **Design docs tab.** Each doc lists context, decision, trade-offs and the pull requests that implement it. Try *Accept* on the draft: it refuses, because no decision has been made.

## Why it is built this way

| Choice | Why | What it costs |
|---|---|---|
| React front end, Node and Express API | One language end to end, so a reviewer reads both sides of a change | Rules are plain pattern checks and miss anything that needs types |
| Rules carry teaching text | A review comment should explain the risk | Each rule needs a sentence a junior engineer can act on |
| The API refuses comments on lines not in the diff | A comment must point at real code | Stale line numbers need a refresh |
| In-memory data | Each visitor session starts from the same sample | Comments reset when the server restarts |

## Technical details

- `src/review.ts` rule table and verdict; `src/app.ts` Express routes (`/api/prs`, `/api/prs/:id`, `/api/prs/:id/comments`, `/api/docs`, `/api/docs/:id/accept`, `/health`).
- `web/main.tsx` React app, bundled with esbuild; sample data in `src/data.ts` is invented.
- `npm run typecheck`, `npm test` (node test runner), `npm run build`, `npm start` (PORT, default 8080).
