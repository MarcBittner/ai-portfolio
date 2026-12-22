# member-box-platform

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://member-box-platform-demo.tanglement.dev

![shared components, experiment result, gateway limit and prompt guard](docs/screenshot.png)

A beauty box subscription has several product teams: one for the sample box, one for the full-size box, one for the quarterly edit. They need the same buttons, the same rules at the front door and one honest way to tell whether a new feature helps. This demo is that shared layer. All members, prices and teams are invented.

## Try it

The live site sleeps when idle, so the first load can take a minute.

1. Under **One component library**, set **Accent color** to **Blush** and press **Check and release**. The release is blocked because white text on it cannot be read. Choose **Plum** and press it again: all three cards change to kit v2.
2. Press **Send 400 members through the gateway**. Group B adds more products but its p95 time is far worse than A's, so the answer is **Hold B**.
3. Switch on **Cache the product picks** and send again. The speed gap closes and the answer is **Ship B**.
4. Press **Press skip 8 times as one member**. Five requests are accepted and three get `429`.
5. Press **Send through gateway** under **Guard rail for AI features**. The email, card number and phone number are gone before the app sees the text.

## Why it is built this way

- Shared parts live in one library (`src/kit`) with a release check, so an unreadable color is stopped once instead of found by three teams.
- The gateway assigns experiment groups and counts results, so every team is measured the same way and a caller cannot choose its own group.
- A lift in add-ons does not ship if it adds more than 100 ms at p95. Speed is compared between the two groups, so a slow server affects both alike.
- Rate limits and prompt cleaning sit in the gateway, where one change covers every service.

## Technical details

- Next.js 15, React 18, TypeScript and Chakra UI.
- Kong 3.9 in DB-less mode (`gateway/kong.yml`) with three custom Lua plugins: `member-experiment`, `route-stats` and `prompt-guard`, plus Kong's bundled rate limiting, correlation id and IP restriction.
- One Docker image. Kong takes the public port and Next.js listens only on the loopback address behind it.
- Tests: Vitest for the release check and the ship or hold rule. The Lua plugin files are also run in Vitest against a stand-in for Kong's API.
- The slow product-pick service is a timed delay, and which members add a product is fixed sample data, so the lift repeats on every run.
- Not included: sign-in, a database, React Native screens, and outside monitoring or analytics services. Counters live in gateway memory and reset on each run.

```sh
docker build -t member-box-platform . && docker run -p 127.0.0.1:8080:8080 member-box-platform
```
