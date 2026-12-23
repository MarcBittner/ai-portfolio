# home-screen-speed-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://home-screen-speed-check-demo.tanglement.dev

![streaming home screen with its speed budgets passing](docs/screenshot.png)

A streaming app's product and design people keep asking for more on the home screen, and each request can make it slower to open. This demo adds two such requests to a home screen, measures what each one costs, and says in plain words whether it can ship and what to fix first. The titles and artwork are invented.

## Try it

1. Open the page. The badge reads **Hold** and all three budgets in the table are **Over**.
2. Under **Front-end fixes**, tick all four boxes. The badge changes to **Ready to ship**.
3. Tick **Add a "Continue watching" row** and **Use sharper artwork for new TVs**. It still reads **Ready to ship**.
4. Untick **Send artwork sized to the tile**. It reads **Hold**, and **Note for product and design** names the overrun and the next step. Tick the box again.
5. Click a title, then use the arrow keys as a TV remote and press **Enter**. The **Selected** line shows your choice, and the rows draw and load as you reach them.

## Why it is built this way

- The three budgets count tiles, artwork bytes and catalog bytes, not milliseconds. The counts come out the same on a fast laptop and a slow one, so a release is not held or passed by luck. Timings are shown beside them.
- The budgets cover opening the screen, which is what a viewer waits for. Later browsing does not change the verdict.
- Rows and artwork are loaded by the page's own code, not a carousel library, so the remote focus and what is drawn cannot drift apart.
- The note is written from the measured numbers, so product and design read the same result the engineer does.

## Technical details

- Vue 3 single-file components built with Vite. `TitleCard` and `TitleRow` are the reusable pieces.
- A small Node REST API: `GET /api/rows?offset=&limit=&continue=` and `GET /api/art/:id.svg`. Artwork is generated and padded to a set weight.
- Row windowing uses the strip's scroll position, lazy artwork uses `IntersectionObserver`, and downloaded artwork is read from the browser's resource timing entries.
- `src/lib` holds the budget, note, windowing and remote movement rules as plain functions.
- Tests: `node:test` for those rules and for the API. No video playback, accounts or saved state.
- Run it: `npm ci && npm run build && npm start`, then open `http://localhost:8080`.
