# Test a new data mapping before it changes commissions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://producer-file-onboarding-replay.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Insurance carriers each send their agent file in their own shape. One wrong translation and
agents are paid at the wrong rate, or not at all. This app keeps the raw rows and shows what a
changed mapping would do to records and commissions before it goes live.

**Live demo: [producer-file-onboarding-replay.demo.tanglement.ai](https://producer-file-onboarding-replay.demo.tanglement.ai)**

The carriers, people, numbers and sales are invented.

![A fix previewed against records on hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/producer-file-onboarding-replay/docs/main.webp)

## Try it

1. The page opens on **Granite Mutual**, with four records on hold and five sales that cannot be paid. The fix is already previewed: three records released, and the commissions that change are listed.
2. Press **Publish and replay**. The numbers at the top update from the same raw rows.
3. Press **Try a wrong mapping**, which swaps the id and upline columns. The preview says it is blocked and names the clean records it would hold.
4. Press **Rebuild from the log**. It reports whether the checksum matches the live records.
5. Open **Cedar Life & Health** and press **Draft mapping from this file**. Column and code choices are marked, mostly "model" or "rules". Then press **Publish and replay**.

## What it does

| Part | What it does |
|---|---|
| Mapping | Which column and which code means what |
| What a replay would change | Checks, released and held records, commission totals |
| Live producer records | Each agent, clean or held with the reason |
| Event log | Files, sales, published mappings and replays |
| Run the gate eval | Good and broken mappings put through the publish checks |
| The raw file | The carrier's rows as received |

## How the AI is kept honest

- **A model's column choice has to fit the values.** An id, number, state or date column is checked for that shape, and otherwise fixed rules look for the column. The limit: the check is loose for names, lines and levels, so a person should read the choices.
- **Known codes are not left to the model.** A line or level word the rules know is translated as the rules say. The date format is read from the data, and a column whose dates fit two formats is read as month first.
- **A publish is checked on the server.** Each field needs its own column. A first mapping must read at least 3 in 4 rows cleanly. A later one may not hold a record that is clean now.
- **The preview shows the money.** It gives commission totals, and when a later mapping passes, the level, line and commission changes. The limit: the server does not ask for a preview, and a passing change can still move or stop payments.
- **The raw rows are kept.** A published mapping is added to the log, and records are computed from the rows again.

If there is no model answer, the rules draft the mapping and the page says so.

![A mapping blocked because it would hold working records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/producer-file-onboarding-replay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> S[Go server]
  S --> L[Event log, one per visitor]
  L -->|live mapping| P[Records computed from raw rows]
  S -->|headers, one example each| M[Chat completions endpoint, optional]
  M --> F[Fit checks and rules] --> S
  S --> G[Publish checks] --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library |
| Page | HTML with a plain script |
| Storage | An event log held in memory |
| AI | An optional chat completions endpoint |

## Run it

Needs Go 1.22 or later.

```bash
go test ./...
go run ./cmd/onboard eval
go run ./cmd/onboard          # http://localhost:8080 by default
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

- **Privacy:** a draft request carries each column header with one value from the second data row of the file, so a name and a number go to the model. It also carries your session id.
- **Approval:** publishing needs a name of at most 40 bytes. The page fills in one, and no identity is checked.
- **Data:** logs are in memory, up to 500 visitors, and are lost on restart. The server refuses to publish when a log holds 200 events or more.
- **Rates:** commission is 10, 12 or 15 percent by contract level.
- **Tests:** the Granite fix, replay, the live mapping, a wrong model choice, the eval and the publish flow over HTTP.
- **Not included:** file upload, a database, sign-in and new carriers. The two carriers and their known header words are written in code.
