# Quarter goals and risk desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://quarter-goals-risk-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin](https://img.shields.io/badge/Kotlin-2.0-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)

A team lead has one quarter, four goals and five engineers, and a choice can cost someone's
days. This desk shows the cost as you choose, says why a goal is at risk and drafts the weekly
update.

**Live demo: [quarter-goals-risk-desk-demo.tanglement.ai](https://quarter-goals-risk-desk-demo.tanglement.ai)**

The team, goals and numbers are all invented.

![Goals with confidence figures and the team's load](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quarter-goals-risk-desk/docs/main.webp)

## Try it

The demo is shared, so press **Reset the plan** first.

1. Under **Issues spotted by the desk**, press **Raise and resolve** on Ben's overload. A task moves to someone with room, and the desk says which.
2. Under **Decisions that need product, design or analytics**, pick "CSV and Parquet" for the export. Eli takes on nine more days and the goal's confidence moves.
3. Pick "Keep every page, dedupe" as well. Eli is now over capacity. Raise that issue: the desk answers that no one has room and to cut scope or move the date.
4. Press **Write the weekly update**. A line under it says whether a model or code wrote it.

## What it does

| Part | What it shows |
|---|---|
| Goals | Each goal's confidence, status, reasons and tasks |
| Team load | Days carried against capacity, on-call included |
| Decisions that need product, design or analytics | Open questions, each option with its added days and risk until you choose |
| Issues spotted by the desk | Problems found by rules, each with a button |
| Weekly update | A short note on where the quarter stands |
| What was decided and led | A log of your choices |

## How the AI is kept honest

- **The model only words the update.** It is given facts that code worked out and sets no figure in the plan. The limit: its wording can still mislead.
- **The model's digits are looked up in the facts.** A run of digits that is not there throws the draft out, code writes the update and the page says so. The limit: a number with a comma is checked in pieces, and a real number used wrongly passes.
- **Confidence comes from named causes.** Unowned tasks, open decisions, owners over capacity, slow reviews and a missing alert each take points off. The limit: the weights are chosen for the demo.
- **Issues are found by rules.** Code looks for the same few problems after each change. The limit: a problem with no rule is not seen.

![A decision's added days and the issue it raises](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quarter-goals-risk-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> S[Built-in HTTP server] --> L[Plan and rules]
  L --> F[Facts] --> M[LLM gateway, if set] --> C[Number check] --> P
  L --> B[Update written by code] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Language | Kotlin on JDK 21 |
| Server | The HTTP server built into the JDK |
| JSON | Jackson |
| Page | One HTML file with an inline script |
| Build and tests | Gradle |

## Run it

You need JDK 21 and Gradle 8.10. From this folder:

```sh
gradle test jar
java -jar build/libs/app.jar
```

Then open http://localhost:8080. Set LLM_GATEWAY_URL to a model gateway that needs no key or model name; without it code writes the update.

## Technical details

- **Endpoints.** `GET /health`, `GET /api/state`, and `POST /api/decide`, `/api/resolve`, `/api/brief` and `/api/reset`.
- **Status.** A goal is on track from 75, at risk from 50, and off track below that.
- **State.** Held in memory and shared by visitors. **Reset the plan** restores the starting plan.
- **Tests.** Confidence rules, decision effects, resolving including the no-room case, the number check and some of the routes.
- **Not included.** Sign in, a database, or links to a real issue tracker.
