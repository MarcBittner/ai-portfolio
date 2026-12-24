# Manga Reader App Handoff

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://manga-reader-app-handoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Someone reads a manga chapter on a laptop and wants to go on with it on a phone. The phone apps come from
another team, and old versions stay in use. This app shows the web reader, where each phone version
would open, and which features are safe to release.

**Live demo: [manga-reader-app-handoff-demo.tanglement.dev](https://manga-reader-app-handoff-demo.tanglement.dev)**

The comic, the app versions and the reader shares are invented.

![The web reader beside the phone handoff card](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/manga-reader-app-handoff/docs/main.webp)

## Try it

1. Under **Read on the web**, press **← Next page**. Manga runs right to left, so next is on the left. The phone card follows to page 4.
2. Under **Continue on phone**, set **Phone app** to iOS 4.1. That version cannot open a page, so it starts at page 1, and the link has no page in it.
3. Set **Saved on phone** to page 2, set the phone back to iOS 4.4, and tick **Phone was read more recently**. The phone keeps page 2 and offers page 4.
4. Set **Partner API** to **Renamed a field**. The reader names the first 3 missing fields and counts the other 7. Then try **Down**, which offers **Try again**.
5. Under **What can the squad ship?**, change **Readers who must be covered** from 80% to 60%. The ready count goes from 2 of 4 to 3 of 4.

## What it does

| Part | What it does |
|---|---|
| Read on the web | A right-to-left reader in English or Spanish, with buttons and arrow keys |
| Partner API | Picks how the other team's service behaves: healthy, slow, empty, down or changed |
| Continue on phone | Works out where a phone opens, in which language, and the link that is sent |
| What can the squad ship? | Compares each feature with the share of readers whose app supports it, and names who acts next |

## Why it is built this way

- **A changed response is caught before it is drawn.** The page checks the fields it needs. If some are wrong, it names the first three and counts the rest it found, instead of showing blank panels. It checks type and presence only. A caption in the wrong language would pass.
- **The link carries what that app version understands.** Page and language are left out for versions that ignore them, and an app that opens no links gets the web reader. The list of what each version can do is typed by hand, so it is only right while someone keeps it so.
- **A newer place on the phone is kept.** The web does not push the reader back. Here "newer" is a box you tick. A real app would have to compare reading times.
- **Both platforms must pass on their own.** A feature is ready when iOS and Android each reach the share you set. An average would hide a weak platform. The shares are sample figures.

![The reader naming three changed fields of the partner response and counting the rest](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/manga-reader-app-handoff/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Partner API stand-in on the Node server] --> C[Field check]
  C -->|ok| R[Web reader: React]
  C -->|wrong| E[First three wrong fields and a count]
  R -->|page and language| H[Handoff rules]
  V[App version table] --> H
  V --> P[Release table]
  H --> L[Phone landing and link]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, Vite |
| Server | Node 22 with its built-in HTTP server; it also plays the partner service |
| Data | One chapter in `shared/chapter.json`, no database |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
cd projects/manga-reader-app-handoff
npm install
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** the page has no accounts and stores nothing. A reload starts again.
- **Faults:** the slow mode waits 2.5 seconds, and the down mode answers 503.
- **Release table:** a feature the newest app version lacks goes to the partner team. One that only waits for updates goes to the web team, behind a fallback.
- **Limits:** the phone is simulated. No app opens, and the link points at an example address. The page checks the response in the browser, so the partner service is not told about a fault.
- **Tests:** cover the field check, the release table, the healthy, changed and down modes, and the handoff to iOS 4.1, iOS 4.4, Android 4.0 and a phone without the app. The handoff to Android 4.2, which ignores the language, and the slow and empty modes are not tested.
- **Not included:** real iOS or Android apps, sign-in, saved reading positions, or more than one chapter.
