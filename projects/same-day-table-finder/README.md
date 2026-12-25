# Same-day table finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://same-day-table-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Someone wants a good table tonight, but open tables are spread over several booking platforms that
list the same restaurant differently. This app merges three sample feeds into one approved list,
takes a request in plain words and books a table.

**Live demo: [same-day-table-finder-demo.tanglement.dev](https://same-day-table-finder-demo.tanglement.dev)**

The restaurants, feeds, guests and deposits are invented. Visitors share one set of data.

![Search results for a quiet dinner in the West Village](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/same-day-table-finder/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Find tables**. The line under the box shows how your sentence was read, and three tables at Osteria Lume appear.
2. Open the page in a second tab. In the first tab press **Book** on the 7:00 PM row. A $50 test deposit shows under **Reservations**, and the row leaves both tabs.
3. Press **Cancel** on the reservation. The table returns and **Live activity** records it.
4. Under **Editors' list** press **Hide** next to Osteria Lume. Its tables drop out. **Restore** brings them back.
5. Change **What are you after tonight?** to "sushi for 2" and press **Find tables**.

## What it does

| Part | What it does |
|---|---|
| Search | Reads party size, area, food, room noise, price and earliest time from one sentence |
| Results | Open tables with the platforms each was seen on |
| Reservations and live activity | Book, cancel and watch changes arrive in other open tabs |
| Feed import | Counts rows, merged duplicates and rejected rows with the reason |
| Editors' list | Hide or restore a restaurant |

## How the AI is kept honest

- **The model only suggests search filters.** It is asked for area, food and noise level. Party size, price and time come from fixed rules over your words. The limit: it may suggest a food or noise level your sentence does not name.
- **Rules win where they read something.** A suggested value does not replace what the rules found, and a suggested area needs the letters of its first word somewhere in your text. The limit: the rules match known words, so other phrasing can be missed.
- **Search still works without the model.** A failed, slow or unreadable reply falls back to the rules. The page says which one read the request.
- **The database holds one live booking per table.** A unique index refuses a second one. The limit: it covers this app's own data, and the sample platforms are not told.
- **A repeated request key gets no second deposit.** The limit: the page makes a new key on each press, so there the index is what refuses a second booking.

![A booked table with its test deposit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/same-day-table-finder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Three sample feeds] --> I[Merge and vet]
  I --> D[(PGlite in memory)]
  B[Browser page] --> S[Node HTTP server]
  S --> R[Rule reader]
  S -.optional.-> M[Language model]
  S --> D
  S -->|server-sent events| B
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript |
| Server | Node 22 built-in HTTP server |
| Page | TypeScript with no framework |
| Database | PGlite, inside the Node process |
| Model | A chat completions gateway that needs no key, optional |
| Tests | Node test runner |

## Run it

Needs Node 18 or newer.

```sh
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the rules read the request.

## Technical details

- **Matching:** feed rows for the same restaurant and time become one table. Restaurants that are not on the editors' list, rows with a time that cannot be read and rows without seats are rejected.
- **Price:** an amount such as "under $100" maps to a price band from one to four, not to an exact price.
- **Deposit:** $25 for each guest, recorded only. No payment is made.
- **Data:** held in memory, so a restart reloads the sample feeds. The model, when set, receives the sentence you typed.
- **Tests:** feed merging, request reading, the model fallback, double booking, retries, cancellation, hiding a restaurant and the HTTP routes.
- **Not included:** real platform connections, sign-in, payments and dates other than tonight. Without sign-in, any visitor can cancel or reset.
