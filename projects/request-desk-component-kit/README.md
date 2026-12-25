# request-desk-component-kit

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://request-desk-component-kit-demo.tanglement.dev

![the request list and one request with its approval history](docs/screenshot.png)

A team needs a place to ask for work, track it and make sure anything with a security impact is approved by the right person. The rules live on the server, so the screen cannot be used to get around them. The requests and users are invented.

## Try it
1. Press **Ana (requester)**. Under **New request** type a **Title**, tick **Needs security review** and press **Submit**. Open your row in the list and press **Move to in review**: refused with `403`.
2. Press **Raj (engineer)**, open the same row, press **Move to in review**, then **Move to approved**: refused, only a security reviewer can approve it.
3. Press **Mei (security reviewer)**, open the row and press **Move to approved**. The history shows who did what.
4. Submit a request titled `Fix`: the field shows that 5 characters are needed. Submit a longer title, then press **Submit the same request again (a retry)**: nothing is duplicated.
5. Read **What the page called** to see each request and its status code.

## Why it is built this way
- **The server owns the rules.** Breaking one from the page fails the same way as from a script.
- **The screen is made of four reusable parts** (table, form, badge, message) built as standard web components, so different frameworks can use them unchanged.
- **Signed tokens stand in for a sign-in service,** so the permission checks are real without one.
- **A retried submission returns the first result,** so a flaky network cannot create duplicates.

## Technical details
- Node 22 with no runtime dependencies (`node:http`, `node:crypto`, `node:test`). In-memory store, shared by all visitors and reset on restart.
- `GET /api/contract` lists every route. Tokens are HS256 and last an hour. Bodies are capped at 16 KB and pages at 50 rows.
- Tests cover sign-in tokens, roles, allowed status moves, field errors and retries.
- Not included: Angular or React code. The page shows snippets for those, which do not run here. No database, no external sign-in service.

```sh
docker build -t request-desk-component-kit . && docker run -p 8080:8080 request-desk-component-kit
```
