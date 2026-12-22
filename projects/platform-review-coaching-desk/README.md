# Platform review and coaching desk

A desk for the lead of a platform team behind a donation platform. The team changes cloud infrastructure, the deploy pipeline and the database that donations live in. The lead has to hold one standard across those changes, explain each call so the engineer can act on it, and spend the next quarter on what keeps breaking.

Live demo: https://platform-review-coaching-desk-demo.tanglement.dev

All data is made up. Nothing touches a real cloud or repository. The checks are rules in code; no model is called.

## Try this (about three minutes)

1. **PR-412** opens a database port to the internet and turns off deletion protection. The verdict is Block, with the offending lines marked. Open the exception under the port finding and press **Grant waiver**: a security rule is never waived. The deletion-protection finding can be, with a reason, an owner and an expiry of 30 days at most.
2. Read the drafted **coaching note**: the line, what it causes, the change to make, and a stretch opportunity tied to what the engineer wants and keeps tripping on.
3. Press **Try a vague note**, then **Send note**. It is refused: it judges the person and names no line.
4. Look at **PR-418** (pipeline), **PR-425** (Laravel migration that breaks a zero-downtime rollout) and **PR-433** (clean).
5. **Platform health** shows delivery and reliability signals against targets, and a roadmap ranked from incidents and review findings.

## Why it is built this way

A standard is only defensible if it is written down and applied the same way to everyone, so the rules are code with tests, and every exception leaves a name and a date. Feedback is checked before it goes out for the same reason.

## Technical details

- TypeScript API on Node's HTTP server, React front end built by Vite.
- `src/standard.ts` rules, `src/review.ts` findings, waivers and note checks, `src/health.ts` signals and roadmap scoring.
- The server keeps no state: waivers live in the browser tab and are re-validated on every request.
- The checks are line patterns over added lines, meant to show the review practice. A real deployment would parse Terraform plans and run beside a policy engine.

```
npm ci && npm run typecheck && npm run build && npm test && npm start
```
