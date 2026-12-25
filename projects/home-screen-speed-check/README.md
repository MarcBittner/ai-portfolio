# Home screen speed check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://home-screen-speed-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A streaming app's product and design teams want more on the home screen, and each addition can
make it slower to open. This demo adds two such requests, measures what they cost, and says in
plain words whether the screen can ship.

**Live demo: [home-screen-speed-check-demo.tanglement.dev](https://home-screen-speed-check-demo.tanglement.dev)**

The titles and artwork are invented.

![Home screen with all three speed budgets passing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-screen-speed-check/docs/main.webp)

## Try it

1. Open the page. The badge reads Hold and the three budgets in the table are marked Over.
2. Under **Front-end fixes**, tick all four boxes. The badge changes to Ready to ship.
3. Tick **Add a "Continue watching" row** and **Use sharper artwork for new TVs**. It still reads Ready to ship.
4. Untick **Send artwork sized to the tile**. On a desktop-width window it reads Hold, and **Note for product and design** names the overrun and the next step.
5. Click a title, then use the arrow keys as a TV remote and press Enter. The line starting "Selected" shows the title.

## What it does

| Part | What it does |
|---|---|
| Requests | Two boxes for what product and design asked for |
| Front-end fixes | Four boxes that change how the page draws and loads |
| Verdict and table | The verdict, with each budget, its value and its limit once measured |
| Note for product and design | What was asked and whether it can ship, with the overrun when held |
| Home screen | Rows of titles to browse with a mouse or arrow keys |
| Measure again | Reloads the screen and starts a new measurement |

## Why it is built this way

- **The verdict counts things, not milliseconds.** It uses tiles drawn, artwork downloaded and catalog data downloaded; timings are shown beside them without a limit. Limit: how many tiles are near the screen depends on the window size.
- **The budgets cover opening the screen.** Once the first measurement is taken, scrolling and remote presses do not move it. Limit: scrolling before the first measurement is counted in it, slowness while browsing is not judged, and a new measurement taken after scrolling with paged rows on can count rows twice.
- **The page draws its own rows.** It works out which tiles are near the visible part of a strip, so the fix and the remote focus live in one place. Limit: this applies when **Draw only tiles near the screen** is ticked, and a strip's width is read when the row is first drawn.
- **The note is written from the measured numbers.** Code builds the sentences from the same values as the table, so both readers see one result. Limit: a held screen gets at most one next step.

![Home screen held because the artwork is over its budget](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-screen-speed-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Vue page] -->|rows| S[Node HTTP server]
  B -->|artwork| S
  S --> C[Invented catalog and generated SVG art]
  B --> M[Count tiles and bytes]
  M --> J[Budgets and note]
  J --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | JavaScript, Vue single file components, built with Vite |
| Server | Node's built-in HTTP server |
| Data | Invented titles held in code: 16 rows of 24, plus one optional row |
| Loading | `IntersectionObserver` for artwork, scroll position for windowing |
| Tests | Node's test runner over the rules and the API |

## Run it

Needs Node and npm; the container uses Node 22.

```bash
npm ci
npm test
npm run build
npm start            # http://localhost:8080
```

## Technical details

- **Limits:** 80 tiles on the page, 240 KB of artwork and 15 KB of catalog data. A value equal to its limit passes.
- **How it counts:** tiles are the title cards on the page. Artwork is added up from the browser's resource timing entries, and catalog data is the length of the rows replies.
- **Artwork:** each picture is generated and padded to a set weight, 24 KB full size, 8 KB sized to the tile, and larger in the sharper version.
- **Paging:** with that fix on, each request asks for four rows as the screen scrolls or the remote moves down.
- **API:** `GET /api/rows` with `offset`, `limit` and `continue`, `GET /api/art/:id.svg`, and `GET /health`.
- **Not included:** video playback, accounts and saved choices.
