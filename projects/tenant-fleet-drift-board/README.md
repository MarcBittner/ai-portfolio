# Customer fleet drift board

[![Live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://tenant-fleet-drift-board.demo.tanglement.ai)
[![Projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Some software runs as a separate copy for each customer. This board shows which copies differ from the release they should run, and which are failing too often. For each alert it gives a first look before a person takes over.

**Live demo: [tenant-fleet-drift-board.demo.tanglement.ai](https://tenant-fleet-drift-board.demo.tanglement.ai)**

All customers and data are invented, and nothing real is changed.

![The fleet table with drift and error budget for each customer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-fleet-drift-board/docs/main.webp)

## Try it

1. Read the **Fleet** table. Rows marked Page come first. The **Drift** column shows old versions, hand-set values and a change made outside code.
2. Press **First look** on the top row. You see one cause, the evidence lines behind it and a proposed command, labelled as a dry run.
3. Press **Ask the model for a handover note**. With no model configured, a line says the note was not used.
4. Press **Approve dry run**. A message says nothing was run against a real system.
5. Press **First look** on the aurora-health row, then **Close alert**. The message says nobody was paged.

## What it does

| Part | What it shows |
|---|---|
| **Fleet** table | SLA, 30-day budget used, current state, drift and the **First look** button |
| First look | Cause, next step, proposed command, evidence and the causes checked |
| Handover note | A short note from a model, shown if it passes a check |
| **Hand to a person** | A message that the alert went to on-call. It is simulated |

## How the AI is kept honest

- **Code decides and the model writes a note.** Drift, budget, cause and command come from Go code. The causes are four fixed text matches, so a problem worded differently is missed.
- **A note must cite real evidence.** It needs an id such as E1, and a plain id that is not on the alert drops the note. The check does not test whether the sentence follows from the evidence.
- **Some commands drop the note.** A note with `kubectl`, `helm`, `terraform`, `gcloud` or `rm -rf` written as plain words is not shown. Other commands and spellings pass this check.
- **Approval runs nothing.** The app has no connection to a cluster or cloud account.

![A first look with the evidence behind one cause highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-fleet-drift-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] --> API[Go HTTP server]
  API --> Rules[Drift, burn and cause rules]
  Rules --> Data[Invented fleet and evidence]
  API --> Gateway[Optional model gateway]
  Gateway --> Check[Note check]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go 1.22 standard library |
| Page | One HTML file |
| Model | The one behind `LLM_GATEWAY_URL` |
| State | Data built into the program |

## Run it

You need Go 1.22 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/tenant-fleet-drift-board
go test ./...
go run ./cmd/fleetboard
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** with a gateway set, pressing the note button sends the alert title, the finding and the evidence lines to it. An `x-visitor-id` header carries the first `x-forwarded-for` address.
- **Model calls:** a busy reply (429) is retried twice, 10 seconds apart.
- **Without a model:** the page says the note was not used and the finding stays.
- **Data:** 8 customer instances and 3 alerts, written by hand.
- **Paging rule:** a page needs a high error rate over a long and a short window. The pairs are one hour with five minutes, at about 14.4 times the allowed rate, or six hours with one hour, at about 6 times.
- **Budget:** the SLA sets the minutes of downtime allowed in 30 days. When no page applies, a ticket is raised at about 75% of that, or at about the allowed error rate over six hours.
- **Not included:** sign-in, a database, live telemetry and running any command.
