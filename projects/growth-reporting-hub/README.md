# Growth Reporting Hub

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://growth-reporting-hub-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

An agency runs ads for several mobile apps. The numbers sit in ad networks, attribution tools and
app stores, and each client wants a report without seeing another client's data. This app puts the
reports, the ad files and the health of each data feed in one place.

**Live demo: [growth-reporting-hub-demo.tanglement.ai](https://growth-reporting-hub-demo.tanglement.ai)**

All clients, apps, spend and feeds are invented.

![Spend by channel with a forecast to the end of the month](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/growth-reporting-hub/docs/main.webp)

## Try it

1. On **Reports**, set **Group by** to `creative`. The table now has one row per ad, and the projection below gives a month-end total of $79,625.
2. Tick **hide revenue and ROAS**, press **Create share link** and open the link. The shared page is read only and says "hidden" in both columns.
3. Open **Creative** and press **Upload a 24 MB file, drop the connection halfway**. It goes on from where the server stopped and ends with a checksum.
4. Press **suggest tags and copy** on the first file. Each ad line is marked as passing or gets a reason. Then press **Accept the lines that pass**.
5. Open **Integrations**. The iOS store feed is failing with "401 credentials expired (not retried)". Press **Run now** on the attribution partner a few times. Some runs show 3 attempts with waits of 1 and 2 seconds.

## What it does

| Tab | What it does |
|---|---|
| Reports | Spend, installs, trials and return by channel, app, ad or day, with a forecast and share links |
| Creative | Ad files by idea, suggested copy, large uploads and folder sync |
| Integrations | State, success rate and run history of five data feeds |

## How the AI is kept honest

- **Code checks each ad line before it is saved.** A line over 90 characters or with a word such as "guaranteed" or "cure" is refused, also when it is sent straight to the API. Limit: it is a short word list. "Clinically proven to end insomnia" passed, and tags are not checked.
- **The page says who wrote the lines.** With no model, fixed templates fill in and the note says so. Limit: the model's name is whatever the endpoint reports.
- **Reports stay inside one client.** Asking for another client's app is refused in GraphQL and in MCP. Limit: the client is a request header with no sign-in, and suggesting or accepting copy does not check the client. Both worked on another client's file.
- **A dropped upload goes on from the last piece.** The server refuses a piece that starts in the wrong place, and checksums the whole file. Limit: it keeps the checksum, not the file.
- **An expired login is not retried.** A rate limit is retried up to 4 attempts with doubling waits. Limit: the feeds are scripted, and the waits are recorded, not spent.

![Suggested ad lines, each marked as passing or refused with a reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/growth-reporting-hub/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> G[GraphQL]
  T[Agent tools] --> M[MCP endpoint]
  B -->|file pieces| U[Upload]
  G --> R[Reports in client scope]
  M --> R
  G --> C[Copy check]
  C -.->|if configured| L[Model endpoint]
  G --> I[Scripted feeds]
  R --> D[(Data in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22 with Express |
| API | GraphQL through `graphql-http`, and MCP at `/mcp` |
| Page | React 18, built with `esbuild` |
| Data | In memory, generated at start |
| Model | An optional one, at the address in `LLM_GATEWAY_URL` |
| Tests | The test runner built into Node, through `tsx` |

## Run it

Needs Node 22.

```bash
cd projects/growth-reporting-hub
npm ci
npm run typecheck
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** visitors share one copy of the data. A share link opens for whoever has it. With a model configured, the idea behind an ad, the file type and the visitor's network address go to it.
- **Forecast:** a straight line through the last 28 days, with a band around it. It knows nothing of seasons or planned budgets.
- **Share links:** a link stores the client and the view, and counts the numbers again when opened. The newest 500 are kept, until a restart.
- **Uploads:** pieces of 256 KB, up to 150 MB a file.
- **MCP:** three read-only tools: performance, projection and feed health.
- **Tests:** 11 tests cover totals, client scope, forecasts, share links, uploads, sync, retries, copy checks and MCP.
- **Not included:** sign-in, real ad networks or stores, and stored files.
