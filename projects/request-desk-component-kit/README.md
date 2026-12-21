# request-desk-component-kit

A work-request desk with two parts that have to agree: a Node.js REST API that decides who may do what, and a front
end made only of a small reusable component kit. People ask for work, engineers move it along, and anything flagged
for security can only be approved by a security reviewer.

Live: https://request-desk-component-kit-demo.tanglement.dev (fictional requests and users)

## Try it (about 3 minutes)

1. Sign in as **Ana**, open a request and try to move it. The API answers 403: requesters cannot change status.
2. Sign in as **Raj**, open the SSO request, move it to *in review*, then try *approved*. 403 again: it is flagged for security.
3. Sign in as **Mei** and approve it. The history under the request shows who did what.
4. Create a request with a one-word title to see field errors (422). Create a valid one, then press the retry
   button: the same Idempotency-Key comes back, so nothing is duplicated.
5. Read **What the page called** to see every request the page made and its status code.

## Why it is built this way

- **The API owns the rules.** Roles, the security approval rule and the allowed status moves live in the Node code; the
  page only shows the answers. A rule broken from the page fails the same way as from curl.
- **A kit, not a page.** `kit-table`, `kit-form`, `kit-badge` and `kit-toast` are standard web components with
  properties in and events out. Angular, React and Vue can each use them as they are; the page shows the three snippets.
  Those snippets are not running in the demo, which uses a plain script tag.
- **Signed tokens stand in for an identity provider.** The sign-in buttons issue short-lived HS256 tokens so the
  API's bearer-token checks are real. Swapping in an external provider means replacing `src/auth.js` with a verifier for its keys.
- **Safe retries.** A POST with an Idempotency-Key replays the first answer instead of creating a second request.

## Run it

```
npm test
npm start     # http://localhost:8080
```

## Technical details

- Node 22, no runtime dependencies: `node:http`, `node:crypto`, `node:test`. In-memory store, reset on restart.
- `GET /api/contract` lists every route; `GET /health` is the liveness check.
- Request body limit 16 KB, page size capped at 50, token lifetime one hour.
- Container: `Dockerfile`, listens on `$PORT`.
