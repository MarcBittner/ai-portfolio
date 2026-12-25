# Site Route Cutover

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-route-cutover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A team is rebuilding a membership website while people keep signing in and changing plans
on it. This app moves one page at a time to the new version, and holds a page back when a
check says the move would sign members out or change what search engines see.

**Live demo: [site-route-cutover-demo.tanglement.dev](https://site-route-cutover-demo.tanglement.dev)**

The members, prices and both sites are invented.

![Migration board with a failing sign-in check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-route-cutover/docs/main.webp)

## Try it

1. Press **Reset demo**. In the **Sign in** row, the check **Stays signed in on old pages** fails. Press **50%** in that row: the move is refused and the message names the check.
2. Press **Also write the old sign-in cookie**, then **50%** again. The page moves to half of visitors.
3. Press **Send 500 visitors**. The table shows how many used each new page, and 0 signed out on the next page.
4. In the **Sign in** row press **Open new page**, then **Sign in**, then **Open old account page**. You are still signed in as Sam Rider.
5. Press the button that changes to the annual plan. The charge after credit for unused days is $188.00.

## What it does

| Part | What it does |
|---|---|
| Visitors on new page | Sets the share of visitors sent to each new page: 0, 10, 50 or 100 percent |
| Checks before moving | Compares search title and address, and tests sign-in across old and new pages |
| Old page | Removes the old version of a page |
| Send 500 visitors | Runs test visitors through the current split and counts who is signed out |

![The test visitors table after the sign-in page moved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-route-cutover/docs/after.webp)

## Why it is built this way

- **A share cannot go up while a check on that page fails.** The server refuses the move and says which check. The limit: until the old page is removed, preview links open either version at any share.
- **A visitor already on a new page stays there as the share grows.** A hash of a visitor cookie places them. The limit: clearing the cookie can change the side, and a rollback moves people back.
- **The new pages accept the old sign-in cookie.** So people signed in on the old site stay signed in. The limit: old pages read only the old cookie, so while the old account page is live, new sign-in has to write it too.
- **Removing an old page needs 100 percent and passing checks.** After that the share cannot be moved back. The limit: **Reset demo** restores it, which a real site could not.

## Architecture

```mermaid
flowchart LR
  V[Visitor] --> M[Middleware sets visitor cookie]
  M --> P[Old or new page]
  B[Migration board] --> A[Server actions]
  A --> R[(Routes, checks and members in memory)]
  P --> R
  P --> C[Signed cookies]
```

## Stack

| Part | Used |
|---|---|
| App | Next.js 15, React 19, server components and server actions |
| Language | TypeScript |
| Sign-in cookies | HMAC signatures from Node crypto |
| Tests | Vitest |

## Run it

Tested with Node 22.

```sh
cd projects/site-route-cutover
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Old site:** a small stand-in inside the same app, with its own look and cookie format.
- **State:** held in memory, shared by all visitors and reset on restart.
- **Sign-ins:** the new cookie expires after an hour. Set `SESSION_SECRET` to keep the signing key across restarts.
- **Tests:** both cookie formats, the traffic gate, removal rules, the visitor run and the plan change charge.
- **Not included:** a real identity provider, a database, payments and a content system.
