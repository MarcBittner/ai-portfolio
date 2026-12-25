# Member protection mobile service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-protection-mobile-service-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Executives turn up on people-search sites, and each listing needs someone to act. This
phone-sized web app lets a member press one button, checks five sources, and opens one case
for each real listing.

**Live demo: [member-protection-mobile-service-demo.tanglement.ai](https://member-protection-mobile-service-demo.tanglement.ai)**

The people, sources and listings are invented.

![A scan showing which of five sources list the member](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-protection-mobile-service/docs/main.webp)

## Try it

1. Open **Scan** and press **Scan my exposure**. Five sources are checked, and two show a listing for Alice.
2. Press it again. Within 60 seconds the answer comes from cache.
3. Open **Alerts**: one case per listing, with a severity and the reasons for its score.
4. Under **Signed in as**, choose **Analyst**, open **Ops** and press **Make it fail** on the first source.
5. Switch back to Alice, open **Scan** and press **Force fresh scan** three times. The other sources still answer. The broken one fails twice and is then skipped.

The demo is shared, so another visitor's scans and faults can show up in yours. Press **Recover** when you are done.

## Screens

| Screen | What it does |
|---|---|
| Start | Says what the app does |
| Scan | Checks the five sources, from cache or fresh |
| Alerts | Cases with severity, score and reasons |
| Ops | For the analyst: scan counts, event counts, and a switch to break a source |

## Why it is built this way

- **Scans are cheap to repeat.** A result is cached for 60 seconds, two scans of one member at the same moment share one run, and no more than three source checks of a run go out at once. Limit: the cache is in memory, and Force fresh scan skips it.
- **A failing source is set aside.** After two failures in a row it is skipped for 30 seconds, unless a check already running then succeeds. Limit: a source that hangs without failing is not timed out.
- **A repeat finding does not open a second case.** Listings pass through an event queue, and one case exists for each member, kind and value, ignoring capitals. A failed step is retried with growing waits, four attempts in all, then parked for replay.
- **A member's scan uses the id in the sign-in token.** An id sent with the request is ignored. Limit: the demo tokens are public and the token check is not strict, so this shows the idea and protects nothing.
- **Some values are masked before storage.** A value that is one email address is masked, and so is a ten digit phone number written plainly. A home address with no @ in it loses the text before its first comma. Limit: other shapes, and a street sent as another kind of finding, can be stored readable.

![Alerts, one case for each listing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-protection-mobile-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React app] --> A[HTTP service]
  A --> S[Scanner with cache and breakers]
  S --> B[Five simulated sources]
  A --> Q[Event queue]
  Q --> C[Score and case]
  C --> D[(SQLite)]
```

## Stack

| Part | Choice |
|---|---|
| Service | node:http, TypeScript run directly by Node |
| Page | React, Vite |
| Data | node:sqlite |
| Tests | node --test |

## Run it

Needs Node and npm. `package.json` asks for Node 22.18 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/member-protection-mobile-service
npm install
npm test
npm run web:build
npm start        # http://localhost:8080
```

## Technical details

**Privacy.** The demo scan stores a made-up profile link that holds the member id. Masking applies to the stored value, not to the member id, source name or idempotency key.

**Limits.** Sources are simulated. Sign-in is demo tokens, not accounts. Storage is in memory unless `DB_PATH` is set, so a restart clears the data.

**Tests.** They cover the cache, the shared run, the three-at-once cap, the breaker, retries, replay, masking, and the sign-in, scan and event routes over real HTTP.

**Not included.** Real sources, real accounts, sending messages and a native mobile app.
