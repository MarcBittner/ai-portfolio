# Patient lab record ingestion with quarantine and replay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-record-ingest-replay.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Clinics send lab results to a shared service. One partner then sends its whole history and everyone
else waits. Some rows also arrive with codes nobody recognises. This app shows both problems and
their fixes.

**Live demo: [tenant-record-ingest-replay.demo.tanglement.ai](https://tenant-record-ingest-replay.demo.tanglement.ai)**

All customers, patients and values are invented.

![A large backfill arrives and every customer stays inside its target](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-record-ingest-replay/docs/main.webp)

## Try it

1. The page opens on **One shared queue**, with three of four customers missing their target. Press **A queue per customer**. With the default cap of 4 workers, all four are then inside target.
2. In the quarantine table press **Fix this** on the row with code GLU-SER. Press **Try a wrong rule**. The unit conversion fails and the button reads **Blocked: cannot be approved**.
3. Press **Ask the model**, read the checks, and if they pass press **Approve and replay these rows**. The rows held for that code are released. Rows held for another reason stay. If no model answers and a synonym table knows the name, the table proposes and says so.
4. Press **Rebuild the store from the log**: the checksum matches. Press **Resend the whole feed** once: the records are counted as duplicates.
5. Press **Run the checks eval** to see how the checker scores on labelled rules.

## What it does

The app is one page with four numbered parts.

| Part | What it does |
|---|---|
| Backfill | Compares one shared queue with a queue per customer, and sets the worker cap |
| Quarantine | Counts received, stored, held and duplicate rows, and proposes a rule for an unknown code |
| Resend and rebuild | Sends the feed again, rebuilds the store from the log, or starts over |
| Checks eval | Runs the checker on correct and wrong rules |

## How the AI is kept honest

- **The model proposes and code checks.** The test code must be on a short list of five, and the unit factor must be within 1% of the known one. The name is also compared where the synonym table can read the row. Converted values must be possible, with a typical middle value. A rule that is wrong but passes all of these is not caught.
- **The server checks again at approval.** Approval runs the same checks on the stored proposal, so the disabled button is not the only guard. It still relies on a person to press approve.
- **The model does not choose the customer.** Customer, local code and unit are taken from the held rows. The model's reply supplies the test code, the factor and a reason. The limit: the rule covers later releases only for that customer, code and unit.
- **A record is logged before it is judged.** A mapping approved later can still be applied to it. The log is held in memory and is not saved to disk.

![A wrong rule blocked by failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-record-ingest-replay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Sample feed] --> L[Log]
  L --> V{Validate}
  V -->|passes| S[Store]
  V -->|fails| Q[Quarantine]
  Q --> P[Model or synonym table proposes]
  P --> C{Rule checks}
  C -->|person approves| L2[Rule added to log]
  L2 --> S
```

The queue comparison is a separate simulation and does not feed the store.

## Stack

| Layer | Choice |
|---|---|
| App | Go 1.22, standard library only |
| Page | One HTML file embedded in the binary |
| Data | In memory, one pipeline for each page load |
| AI | A model endpoint set by `LLM_GATEWAY_URL`, with a synonym table as fallback |
| Tests | Go tests for ingestion, rule checks, scheduler and HTTP routes |

## Run it

Needs Go 1.22 or newer. On Linux the race detector also needs a C compiler.

```bash
cd projects/tenant-record-ingest-replay
go test -race ./...
go run ./cmd/ingest eval   # checker accuracy by kind of rule
go run ./cmd/ingest        # http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions server that needs no model name or API key. The app adds `/v1/chat/completions`. `LLM_TIMEOUT` is in seconds, and the default is 60.

## Technical details

- **Privacy:** the prompt carries the local code, its description, the unit and up to four sample values with their source ids. It carries no patient reference.
- **Visitors:** each page load gets its own pipeline. Past 100 of them, the oldest is dropped.
- **Duplicates:** a record is identified by customer, source id and version. A second copy is skipped even if its values differ.
- **Other holds:** the sample also has rows with no patient, no number or a future date, and the page shows them as back to the sender. Dates are judged against a fixed 1 June 2026.
- **Timing:** queue latency comes from a seeded simulation with eight workers, not from load on real servers.
- **Coverage:** five lab tests stand in for a full terminology service. The eval scores the checker, not the model.
- **Not included:** a durable log, a database, sign-in.
