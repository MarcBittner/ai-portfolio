# Campaign Rescue Call Sheet

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campaign-rescue-call-sheet-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A social campaign can look healthy because views are up, while the result the client pays for
falls behind. This sheet is for the person who runs several client teams. It shows which
campaigns to step into this week, what to move, and the last day it still helps.

**Live demo: [campaign-rescue-call-sheet-demo.tanglement.dev](https://campaign-rescue-call-sheet-demo.tanglement.dev)**

All clients, titles and numbers are invented.

![The call sheet: eight campaigns, what directors report, where they land and what to decide](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-rescue-call-sheet/docs/screenshot.png)

## Try it

1. Read the top row. **The Salt Clock** is reported green with views up 41%, but lands at 71% of its goal. The fix is to move $40,900 to TikTok creators, and the last day to decide is this Wednesday.
2. Press **Approve this plan**. It closes $202,722 of the fee gap.
3. Click **The Salt Clock**, then press **Client needs 3 more days to approve**. The end of the TikTok creators bar turns red: the work would go live 3 days before the date, too late to help.
4. Press **See what changed**. The approved plan now closes $106,051. A new plan closes $159,295, because the freed hours go to **Low Orbit, season 2**.
5. Press **Approve the new plan**. Then click **The Salt Clock** again and read the **Note to the client**, rewritten for the new decision.

## What it does

| Part | What it does |
|---|---|
| Call sheet | Ranks campaigns by the cost of waiting a week, with the director's status beside the forecast |
| Where the hours come from | Shows which team lends, which borrows, and what ten freelance hours would add |
| What can still be live in time | Draws approval, production and live days for each lane, with the last day to decide |
| Overrule the sheet | Lets you fix a choice. The rest is planned around it, or the sheet says how many hours are missing |
| What changed | Compares the approved plan with today's numbers and gives the reason for each difference |
| Use my campaigns | Loads your own campaigns from a CSV file or pasted rows |
| House rules | Changes production times, team hours and thresholds |

A lane is one platform and one kind of work, such as TikTok creators.

## Why it is built this way

- **A closing window beats a big gap.** Each fix is worked out for today and for next Monday. What would be lost by waiting counts in full, and what can wait counts at 25%.
- **Money and hours follow different rules.** Money moves only between lanes of the same campaign, and booked money stays. Hours can move between teams, but a quarter of the lent time is lost to the handover.
- **No client pays for another's rescue.** Work is stopped only if its campaign ends no further from its target than before.
- **Thin results are not trusted.** A lane with fewer than 15 results a week cannot receive money, and its forecast uses the campaign's average cost, or its own if that is worse.
- **The plan is the best one under these rules.** Every combination that could win is compared. A test checks the answer against a full search on 150 random portfolios.

![The same campaign after a slower approval, with the closed lane and the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-rescue-call-sheet/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI] -->|built files| U[React screen]
  U --> E[Planning engine]
  C[CSV or edits] --> K[Checks] --> E
  E --> A[Decisions, reasons, client note]
  A --> U
  U <--> S[(Browser storage)]
```

Everything after the first arrow runs in the browser.

## Stack

| Layer | Choice |
|---|---|
| Screen and engine | TypeScript, React 18, built with Vite |
| Server | Python 3.11, FastAPI, uvicorn: built files and `/health` |
| Storage | The browser's local storage |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
docker build -t campaign-rescue-call-sheet .
docker run -p 8080:8080 campaign-rescue-call-sheet
```

Then open `http://localhost:8080`. For the tests, with Node 22: `cd web && npm ci && npm test`.

## Technical details

- **Forecast:** results so far, plus what the remaining money buys at the last two weeks' cost, plus the unpaid pace times a late lift you can edit. Money a platform cannot take before the date is not counted.
- **Fee gap:** the annual client fee times the missing share of the target. It weighs clients against each other and does not predict lost revenue.
- **Privacy:** the server has no route that accepts data, and the page's security policy blocks it from sending any. Each visitor has a separate sheet. **Reset sample data** restores the sample.
- **Your own data:** one row per lane, at most 60 campaigns with 7 lanes each. A file with errors loads nothing and lists the lines to fix.
- **Limits:** cost per result is flat up to the weekly ceiling you enter. Public holidays are not skipped. Money cannot move to a lane without results, so a platform you have never tried is not suggested.
- **Not included:** connections to ad platforms, sign-in, a shared team view. No language model is used: the note is written from the plan by rules.
