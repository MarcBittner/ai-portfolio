# Terminal Wave Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terminal-wave-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A payment company replaces card terminals at its merchants in waves. The outside warehouse says
how many are ready, but some of those are stolen, still in use elsewhere, or loaded with the wrong
payment key. This app checks every serial number, then says which waves may ship this week.

**Live demo: [terminal-wave-release-desk-demo.tanglement.dev](https://terminal-wave-release-desk-demo.tanglement.dev)**

All terminals, merchants, waves and costs are invented.

![Which waves to release and hold this week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terminal-wave-release-desk/docs/screenshot.png)

## Try it

1. Read the headline: *Release Golf North and City recreation this week. Hold Service crews.* The warehouse reports 385 terminals ready, and 264 are proven.
2. In the row **Service crews**, the week of Jan 11 is already picked. Press **Ship Service crews on Jan 11 anyway**. Golf North is now held, and the cost of delay rises from $27,400 to $36,500. Press **Remove the lock**.
3. Press **Order this set**. Two fixes for $600 bring the cost of delay down to $9,600, and Summer camps gets its promised week.
4. Press **Show the case** in the red bar. A stolen terminal took a payment more than three weeks after the theft. Press **Mark as blocked**.
5. Next to *On the shelf, yet selling at a merchant*, press **Show serials**, then **In the bin** on one line. One serial is now in two places, so it becomes a security case.

## What it does

| Part | What it does |
|---|---|
| Headline | What to release, what to hold, and what trusting the warehouse total would have done |
| What to order from the warehouse | The set of fixes with the lowest fee and delay cost together |
| When each migration wave can ship | Eight weeks per wave. Each week shows what blocks it, or what shipping then would cost |
| Fixes and Inbound orders | Order or cancel a fix, or move an arrival week, and the plan changes |
| Serial by serial | The three records side by side, with the rule that was broken and who acts |
| Your files | Paste, upload or edit any of the six CSV files |
| Release note | The decision as text to copy or download |

## Why it is built this way

- **Stock is proven, not reported.** A terminal counts only if the warehouse report, the device register and the sales records agree. Each reported line ends in exactly one place: proven, being fixed, or blocked with a cause.
- **Merchants with a broken terminal come first.** A swap reserve is kept for each model. It covers 95 of 100 resupply periods, and no wave may take it.
- **The plan is the cheapest one, not the first that fits.** A search compares the possible weeks of all waves. Tests check it against brute force on 60 random cases.
- **An override has a price.** Shipping a wave against the advice shows the extra cost and which waves move. If a later change makes the lock impossible, the app says so and leaves the reserve alone.
- **Doubt never becomes stock.** An unknown register state, a damaged serial or a serial listed twice is held until somebody settles it.

![Why a wave is held, and what shipping it anyway costs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terminal-wave-release-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Warehouse, register and sales CSV] --> R[Reader: columns, dates, damaged serials]
  R --> C[Reconcile by serial]
  C -->|proven and fixable units| P[Plan search over 8 weeks]
  W[Waves, standards, inbound orders] --> P
  P --> S[React screen]
  S -->|bin counts, fixes| C
  S -->|locks| P
  A[FastAPI] -->|built files only| S
```

Everything except the FastAPI box runs in the browser.

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, uvicorn. It serves the built files and `/health` |
| Data | CSV text in browser memory, kept in the tab's session storage |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm test && npm run build && cd ..
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" && pytest -q
uvicorn wavedesk.main:app --app-dir src --port 8080
```

## Technical details

- **Privacy:** files are read in the browser tab and never sent. The server has no upload route, and its content security policy allows connections only to itself.
- **Serial numbers:** spaces and hyphens are ignored, and leading zeros lost in a spreadsheet are matched again. A serial rounded to the form `6.01E+11` cannot be repaired, so it is reported.
- **Swap reserve:** swaps are treated as a Poisson process, using the weekly rate and resupply time in the model standards.
- **Fixes:** firmware update, key injection, and inspection. A unit with two faults needs both fixes and waits for the longer one.
- **Limits:** 10 waves, 8 weeks and 60,000 rows per file. A wave ships whole. Waves are compared on cost of delay and a one-time cost for having no slot.
- **Not included:** sign-in, live links to a warehouse or processor, and shared decisions. **Mark as blocked** and **Order** record a decision here. They do not contact anyone. This is not a PCI compliance tool.
