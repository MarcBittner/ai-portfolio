# Funnel release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://funnel-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A shop that sells straight from ads wants new landing pages and offers often, but a page
that sells more can still earn less. Here an agent drafts the page, the price and the
extra offer, and the shop's own rules decide what may be published.

**Live demo: [funnel-release-desk-demo.tanglement.dev](https://funnel-release-desk-demo.tanglement.dev)**

The product, prices and shoppers are invented.

![Release checks failing on a cheaper draft page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/funnel-release-desk/docs/main.webp)

## Try it

1. Leave the goal on **Win more buyers** and press **Draft a new version**. The price becomes $24, two checks fail and **Publish to test traffic** is greyed out.
2. Press **Send failures back to agent**. The price becomes $31 and all six checks pass.
3. Press **Publish to test traffic**. Version 2 converts better but earns less per visitor, so it is rolled back.
4. Choose **Earn more per order**, press **Draft a new version**, then **Publish to test traffic**. Version 3 goes live.
5. Under **Order service**, choose **No store platform** and press **Place test order** twice. The second reply shows "replayed": true.

## What it does

| Part | What it does |
|---|---|
| Your guardrails | Margin floor and price change limit for the main price, share of test traffic, and whether agents may publish |
| Ask the agent | Drafts a page for one of three goals and lists the steps it took |
| Edit the draft | Change the copy, prices, extra offer and terms by hand |
| Live preview of the draft | Shows the last draft of a valid shape: landing page, checkout, extra offer and fallback offer |
| Release checks | Pass or Fail for the draft, with the reason |
| Version history | Published versions and their results, with a way to make an older one live |
| Order service | Returns a new order in the shape of the chosen store platform |

## How the AI is kept honest

- **Publishing runs the checks on the server.** It checks the page shape, banned health words, the margin floor and price step for the main price, funnel steps with terms, and a 4096 byte page size. The limit: **Make live** restores a stored version, even a rolled back one, without checking it again.
- **A page is judged on margin per visitor.** The new version takes over only if that figure is at least as high as the live one, whatever conversion does. The limit: the shoppers are a fixed formula that reacts to prices, not wording.
- **The model writes the copy and sets no price.** It is asked for a headline, subhead, three bullets and button text. The limit: the word list is short, so "Reverses diabetes" passes, and typed terms are not scanned.
- **The publish box covers the built-in agent and the MCP tool.** An agent request that starts with it unticked leaves the draft for you, and `publish_canary` is refused. The limit: the HTTP publish endpoint does not check the box.

![A published version rolled back because margin per visitor fell](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/funnel-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screen] -->|REST| A[Express server]
  M[MCP client] -->|POST /mcp| A
  A --> C[Release checks]
  A --> D[(SQLite in memory)]
  A -.->|copy only, optional| L[Language model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Express |
| Screen | React 18, Vite |
| Data | SQLite in memory through `better-sqlite3` |
| Pages | Liquid templates through `liquidjs` |
| Input checks | Zod |
| Tests | Vitest |

## Run it

Tried with Node 22.

```bash
cd projects/funnel-release-desk
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080. No model is needed. To use one, set `LLM_GATEWAY_URL` to the base address of a chat completions service that needs no key and no model name.

## Technical details

- **Privacy:** there is no sign-in. The browser makes a random workspace id and keeps it for the tab. Order requests hold no name or card data.
- **Limits:** the server keeps 500 workspaces and stores the first 200 orders in each. A repeat of a later order is not replayed.
- **Model:** a call that takes over 15 seconds or fails also falls back to scripted copy.
- **MCP:** `POST /mcp` lists `get_funnel`, `check_release` and `publish_canary`. Send an `x-workspace-id` header of 8 to 64 letters, digits, `_` or `-` to keep state between calls.
- **Data:** kept in memory and lost on restart.
- **Tests:** 16 tests cover the checks, the rendered page, the agent loop, rollback, order replay, workspace separation and the MCP publish rule.
- **Not included:** real store connections, real traffic or a drag-and-drop editor.
