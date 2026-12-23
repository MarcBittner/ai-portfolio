# site-route-cutover

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://site-route-cutover-demo.tanglement.dev

![migration board refusing to move sign-in while a check fails](docs/screenshot.png)

A team is moving a membership website to Next.js while people keep signing up, signing in and paying on it. This board moves one page at a time, sends a chosen share of visitors to the new page, and refuses to move a page that would break something for them. The members, prices and both sites are invented.

## Try it

1. Press **Reset demo**. In the **Sign in** row, the check **Stays signed in on old pages** fails.
2. Press **50%** in that row. The move is refused and the message names the failing check.
3. Press **Also write the old sign-in cookie**, then **50%** again. The message reads *Sign in: moved to 50% on the new page.*
4. Press **Send 500 visitors**. The table shows how many used the new pages, and 0 signed out on the next page.
5. In the **Sign in** row press **Open new page**, then **Sign in**, then **Open old account page**. You are still signed in as Sam Rider. Press **Change to Annual** and the message shows the charge after credit, $188.00.

## Why it is built this way

- Pages move one by one, so a problem is limited to one page and one share of visitors, and going back is one press.
- A visitor is placed by a hash of their visitor id, so raising the share never flips someone back to the old page.
- New pages accept both the old and the new sign-in cookie. New sign-in also writes the old one until the old account page is gone, so nobody is signed out halfway through.
- An old page can only be removed at 100% with checks passing. After that there is no way back, and the board says so.

## Technical details

- Next.js 15 App Router, React 19, TypeScript. Server components and server actions; the forms work without client JavaScript.
- `lib/session.ts` signs and reads both cookie formats. `lib/migration.ts` holds the traffic split, checks, removal rules and the 500-visitor run.
- The "old site" is a small stand-in inside the same app, with its own look and its own cookie format.
- State is in memory: it resets on restart and visitors share it.
- Tests: Vitest for cookies, the traffic gate, removal rules and the plan-change charge; type check and build run in CI.
- Not included: a real identity provider, a database, payments, a content system, a CDN.

```sh
docker build -t site-route-cutover . && docker run -p 8080:8080 site-route-cutover
```
