# Closet Configurator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://closet-configurator-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![three](https://img.shields.io/badge/three-000000?logo=threedotjs&logoColor=white)](https://threejs.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A closet dealer designs a closet with a homeowner, shows it in 3D and quotes a price. Then the
maker changes the parts catalog, and a closet that was already agreed can no longer be built.
This app prices and checks the design, and tests a new catalog on saved designs before it goes live.

**Live demo: [closet-configurator-demo.tanglement.dev](https://closet-configurator-demo.tanglement.dev)**

All dealers, homeowners, prices and catalogs are invented.

![A closet in 3D with its sections, price and fit check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closet-configurator/docs/main.webp)

## Try it

1. Press **Reset sample data**. On **Design**, the sample closet costs $1,862 and the page says **Fits. Every section can be built.**
2. Untick **Instanced rendering**. The same picture goes from 6 draw calls to 28, over the budget of 20, and the count turns red. Tick it again.
3. Open **Release check**. For the California dealer, one saved design would break on catalog 2026.2, so the publish button is off. Press **Pin to** 2026.1 on that design, then **Publish to** that dealer.
4. Back on **Design**, set **Wall width** to 144 and make the third section 36 inches wide. The new catalog stops shelves at 30 inches, so the section turns red and the design cannot be saved.
5. Open **Privacy** and press **Export data**, then **Erase personal data**. The person is gone, the design stays, and the audit log has both lines.

## Screens

| Screen | What it does |
|---|---|
| Design | Sections and sizes, the 3D view, the price, the fit check and saved designs |
| Release check | Prices and problems for saved designs on the next catalog, for each dealer |
| Privacy | Export or erase a homeowner's details, and the audit log |

## Why it is built this way

- **A new catalog is tried on saved designs before it goes live.** The server refuses to publish while an unpinned design would break. Limit: it knows saved designs only. One that is open on screen and not saved is not in the check.
- **A pinned design keeps its old rules and price in the saved list.** Limit: **Open in 3D** quotes it on the dealer's live catalog. A pinned design then shows the new price and may be marked as broken.
- **The server refuses to save a design that breaks a rule.** It runs the same check as the page, so skipping the page does not help. Limit: the rules cover wall width, shelf and drawer width, and depth. They know nothing of doors, windows or uneven walls.
- **Erasing removes the person and keeps the design.** Name, email and address go. The room, sizes and price stay. Limit: a file exported earlier is out of reach.
- **Equal parts are drawn together.** Each material is one draw call, however many parts it has. Limit: the budget of 20 is only shown, it blocks nothing, and marking a broken section adds a call.

![Release check with a design that would break and a disabled publish button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closet-configurator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[React page] --> V[Three.js view]
  U --> A[Node server]
  E[Shared rules: fit, price, parts] --> V
  E --> A
  A --> S[(Dealers and designs in memory)]
  C[Catalog versions] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| 3D | The `three` package with `InstancedMesh` and `OrbitControls` |
| Server | `node:http` on Node 22, no framework |
| Rules | `shared/engine.ts`, used by the page and the server |
| Data | In memory |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
cd projects/closet-configurator
npm ci
npm run typecheck
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in. The dealer is picked from a list, and the Privacy screen lists homeowners of all dealers. A design id only opens under its own dealer. Visitors share the data, so do not type real names.
- **Price:** the price is worked out from the sections. The 3D view is drawn from a parts list. They share the shelf and drawer counts, not one list.
- **Limits:** up to 40 saved designs, and the audit log keeps the last 50 lines. The data resets on restart.
- **Catalogs:** two versions, both written in `shared/catalog.ts`.
- **Tests:** 10 tests cover the fit rules, dealer markup, blocked releases, pinning, erasing and one dealer asking for another's design.
- **Not included:** payments, order files for a factory, and a real parts catalog.
