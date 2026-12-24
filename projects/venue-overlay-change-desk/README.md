# Venue overlay change desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://venue-overlay-change-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a temporary venue's design is frozen, every department wants one more change: a bigger marquee, a camera platform, a second generator. Each looks fine alone. Together they can block the fire lane, hide seats that are on sale, or send the plan back to a reviewer who answers too late. This app is for the manager who has to say which changes go in. It measures them together on the plan, picks the best package that passes, and finds a counter-offer for the rest.

**Live demo: [venue-overlay-change-desk-demo.tanglement.dev](https://venue-overlay-change-desk-demo.tanglement.dev)**

The venue, departments, prices and review times are invented.

![All eight requests on the plan, with six failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/venue-overlay-change-desk/docs/screenshot.png)

## Try it

1. Open the page. All eight requests are in, and the plan fails six of its eight checks. Press **Fire lanes clear**. The plan zooms to the spot: 18 ft left where 20 are needed, between the broadcast compound and a new generator. Each passes alone.
2. Press **Take the best package**. Four requests go in, and all eight checks pass.
3. Open **CR-24**, the main camera platform. It is a Must, but it is left out: it hides seats on sale, and one review comes back a working day after the freeze. Press **Find a counter-offer**. The answer is to lower it from 8 to 6.5 ft. The offer also says what is still lost: 8 wheelchair spaces without a full view.
4. Press **Use this counter-offer**. Five requests are in and everything passes.
5. Press **Issue decision**, which stays off while a check fails. The plan becomes revision 15, and the record names what was taken, what was sent back and why, and who must sign again by when.

## Screens

| Screen | What it does |
|---|---|
| Decide | The verdict, eight checks, the request list and the plan. Tick, drag, resize or reprioritise a request and the checks follow |
| Who signs again | For each reviewer: the facts that changed since they signed, before and after, and the date of their answer |
| Brief and rules | Seats on sale, contingency, dates, rates, review times and rule numbers, to edit |
| Your own venue | Paste a plan and a request list from a spreadsheet |
| Issued | Each decision record, to copy, download or take back |

## Why it is built this way

- **Requests are judged together.** The app tries every combination, 256 for eight requests. One request can break another or make room for it: widening Gate A lets a larger crowd in. One Must outranks any number of Shoulds.
- **The plan is measured, not described.** Clear lane width, distance between tents, free approach to each gate and the line of sight from every seat are calculated from the drawing.
- **Only the right people sign again.** Each reviewer is tied to the facts they signed. An outside review starts when the last department behind its pack has answered. A lower camera changes no seat view, so Ticketing has nothing to sign and the federation review starts two days sooner.
- **A no comes with an offer.** The search moves a request up to 60 ft at full size, nearest place first, then makes it smaller in steps of 10%. A camera platform is lowered instead. The first version that passes every check with the others in place is offered. If none does, the screen says which checks stopped it.

![A counter-offer for the camera platform](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/venue-overlay-change-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Pasted tables or sample] --> P[Checked plan and requests]
  P --> E[Eight checks on one package]
  E --> S[Search over all packages]
  E --> C[Counter-offer search]
  S --> D[Decide screen]
  C --> D
  D --> I[Decision record and next revision]
  F[FastAPI] -->|built files, /health| D
```

Everything except FastAPI runs in the browser.

## Stack

| Layer | Choice |
|---|---|
| Rules and screens | TypeScript, React 18, SVG, built with Vite |
| Server | Python 3.11, FastAPI: serves the built files and `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
docker build -t venue-overlay-change-desk .
docker run -p 8080:8080 venue-overlay-change-desk
```

## Technical details

- **Privacy:** the plan and the requests stay in the browser's local storage. The server accepts no data, so visitors never see each other's work. **Reset sample data** puts the sample back.
- **Rules:** the numbers follow sections of the 2022 California building and fire codes, named on the **Brief and rules** screen. This is a planning aid. The authority decides.
- **Limits:** items are rectangles in line with the site. At most ten open requests and 120 plan items. Seat views are tested against three points along the middle of the field, with fixed row depth and rise. A very large venue takes a few seconds to weigh.
- **Data:** one invented arena, 21 plan items and eight requests.
- **Tests:** the rules are checked against cases worked out by hand: two obstructions that pass alone and fail together, tents just below and above the area limit, a lost gate, a late review, a request that needs another.
- **Not included:** sign-in, CAD import, power and drainage, walking distances, the spread of wheelchair spaces, and review progress after a decision.
