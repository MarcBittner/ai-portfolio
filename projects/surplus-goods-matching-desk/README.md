# Surplus goods matching desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A company with stock it cannot sell has to find charities that can take it in time: some
have no cold storage, a lapsed tax status or a full dock. This desk checks each charity,
splits the lot among those that pass and tracks the shipments.

All data is invented, and the date in the app is fixed.

![A proposed split of one lot with every check shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/surplus-goods-matching-desk/docs/main.webp)

## Try it

1. Start it as in Run it. The first box holds a request for chilled dairy in New Jersey. Press **Find lots**.
2. Press **Match** on the first lot. You see a proposed split, each check with its reason, and the charities ruled out.
3. Under **Try to override the checks**, choose the last charity in the list, one whose tax status has lapsed, and press **Approve anyway**. It is refused with the reasons.
4. Press **Approve** on a proposed line, then **Advance** twice to move the shipment to delivered.
5. Read the impact report: units placed, meals, retail value, delivered units, charities served and a stock check.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Search | Turns a plain request into filters on category, cold storage, region and days to expiry |
| Matching | Splits one lot across passing charities, ranked by unmet need and distance |
| Checks | Tax status on the delivery date, category, cold storage, hazardous goods, shelf life, pallet capacity and quantity left |
| Shipments and impact | Moves each shipment along and reports totals from the database |
| Audit trail | Shows the latest approvals, rule refusals and shipment status changes |

## How the AI is kept honest

A model is optional. Without one, keyword rules read the request and a template writes the note.

- **A model cannot add a category or region.** A reply naming one that is not on the known list is thrown away whole and the keyword rules are used. A reply can still pick the wrong value from the list.
- **The note on a split is checked.** It must name at least one of the plan's charities and use only digit groups found in the plan or its counts. Numbers written as words are not checked. It can still attach a right number to the wrong charity, or add a name that is not there.
- **Approval runs the checks again.** The check and the stock update happen in one transaction, so two approvals cannot take more than the lot holds. The check does not compare the amount with what the charity asked for.
- **The model decides nothing about who may receive.** Those checks are code. The model only reads the request and words the note.

![An override refused, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/surplus-goods-matching-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node HTTP server]
  S --> C[Checks and allocation]
  C --> D[(In-memory SQLite)]
  S -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node, React built with esbuild |
| Data | SQLite built into Node, held in memory |
| AI | A chat endpoint behind LLM_GATEWAY_URL, not needed to run |
| Tests | The Node test runner and a small evaluation script |

## Run it

Needs Node 22.18 or newer. Run this from the project folder.

```bash
npm ci
npm run build
npm start   # http://localhost:8080
```

Run npm test, npm run typecheck and npm run eval to check it. The evaluation reads five
sample requests and runs 100 random sequences of approvals.

## Technical details

- **Privacy:** there is no sign-in. All visitors share one database, and any of them can approve, advance or press **Reset demo data**.
- **Capacity:** pallets already booked count against a charity's weekly limit, and the demo never starts a new week.
- **Limits:** a request body over 8 KB is refused, and a search text is cut to 300 characters.
- **Model:** a slow, failed or unusable reply falls back to the built-in path, and the page says which one wrote the result.
- **Not included:** real charities, carriers, tax lookups and a stored database.
