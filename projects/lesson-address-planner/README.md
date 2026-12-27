# Lesson address planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lesson-address-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.25](https://img.shields.io/badge/Go-1.25-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A learning site shows the same lesson in many courses and languages. Search engines and AI
answers see copies, and may pick the wrong one or none. This app is for the person who looks after
search there. It reads a crawl, picks one address for each lesson and language, and puts the fixes in
the order that costs the fewest searches.

**Live demo: [lesson-address-planner-demo.tanglement.dev](https://lesson-address-planner-demo.tanglement.dev)**

The site, its lessons, search numbers and work estimates are invented.

![What is hard to find, the next fix, and one lesson at 14 addresses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lesson-address-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 16 of 22 lesson versions are hard to find. A Spanish copy of the photosynthesis lesson points to the English one.
2. Press **Ship now** beside "Let crawlers in". It sounds harmless, yet more searches are at risk than before. Press **Undo all**.
3. Press **Ship next ticket** at the top twice. The site is served and crawled again after each. No searches are at risk any more.
4. Press **Release a template bug**. The release check stops it, counts the wrong addresses and names the first three. Press **Roll back**.
5. Press **Fill in the sample crawl**, change a line, and press **Plan this crawl**. You can also paste your own.

## What it does

| Part | What it does |
|---|---|
| One lesson, many addresses | A grid of courses and languages that shows which address is found, competes or points away |
| Detail of an address | Tags now and planned, the reason, and the HTML head the crawler got |
| Tickets | Five changes with their size, your estimate in days, and the searches at risk after each |
| Release check | Holds the new crawl against the plan |
| Searches that need a translation | Pages in a language folder whose lesson was not translated yet |
| Rules and your own crawl | CSV in, address map and sitemap out |

## Why it is built this way

- **The text decides, not the folder.** The app checks the language of each sentence. A page in the Portuguese folder with mostly English text is treated as an English copy. The limit: it knows 13 languages, and trusts the page on others.
- **A copy is told from a rewrite.** Two pages are copies when at least 80% of their three-word runs are shared. A lesson rewritten for another course keeps its own address. The limit: very short texts are easy to misjudge.
- **The order of the tickets is computed.** The app tries each combination of shipped tickets and finds the order that costs the fewest searches. The limit: it assumes one ticket at a time, and your estimates in days.
- **Search and answer engines are counted apart.** Many AI crawlers run no JavaScript, so a lesson that needs it is empty to them. The limit: the app reads signals. It cannot say which address an engine will really choose, or whether an answer will cite it.

![The tickets in order, and a release that was stopped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lesson-address-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  U[React page] --> A[internal/api]
  A --> S[internal/sample: site and crawler]
  A --> R[internal/pages: CSV and HTML reader]
  S --> R
  R --> P[internal/plan: copies, main address, health]
  L[internal/lang: language of each sentence] --> P
  P --> T[Tickets and their order]
  P --> M[Address map and sitemap]
  M --> C[Release check on the command line]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Server and command | Go 1.25, `net/http`, `golang.org/x/net/html` |
| Storage | None. Settings stay in your browser |
| Tests | Go `testing`, Vitest |
| Container | Docker, last stage `alpine:3.22` |

## Run it

Needs Go 1.25 and Node 22 or newer.

```bash
cd projects/lesson-address-planner/web
npm ci
npm test
npm run build
cd ..
go test ./...
go run .
```

Then open http://localhost:8080.

## Technical details

- **Hard to find:** no address of a version offers itself, several do, or the text is missing without JavaScript. Wrong hreflang and sitemap entries count as loose ends.
- **Which address wins:** your pick, then a page in its own language, text on the server, what is found today, the most copies pointing to it, the most links, the shortest address.
- **Regional versions** such as `en` and `en-GB` stay apart, even with the same text.
- **Release check:** build the command with `go build`. Then `lessonaddress check address-map.csv crawl.csv` ends with 0 when the crawl matches the map, 1 when it differs and 2 for a bad file. It expects all five tickets to be shipped.
- **Your crawl:** up to 20,000 addresses or 8 MB. No address in it is visited, and shipping is simulated on the data.
- **Similar texts** are found with MinHash, then compared in full.
- **Not included:** Search Console or keyword tool connections, redirects, a check of live AI answers.
