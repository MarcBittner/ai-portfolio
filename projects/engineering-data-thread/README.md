# Engineering Data Thread

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://engineering-data-thread-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A team building a wing works with outside firms. A requirement says how far the tip may bend.
One firm owns the design model and another runs the simulation. When the model changes, last
month's result no longer proves anything, and that is easy to miss. This app links each result
to the versions it was built on and shows which requirements are still proven.

**Live demo: [engineering-data-thread-demo.tanglement.dev](https://engineering-data-thread-demo.tanglement.dev)**

The parts, firms, figures and file addresses are invented.

![Requirements with their status, and the form that publishes a new version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engineering-data-thread/docs/main.webp)

## Try it

1. With **Viewing as** on `Program engineer (restricted)`, press **Reset sample data**. Three requirements show "Verified" and REQ-3 shows "No evidence". Press the REQ-1 name to see the thread behind it.
2. Under **Publish new version**, set **Item** to `MOD-1`, type 3.2 in **Value** and press **Publish**. REQ-1, REQ-2 and REQ-4 turn to "Stale evidence".
3. In the claim box keep `REQ-1 is verified by SIM-1` and press **Check claim**. The answer is "Stale" and names the replaced model version.
4. Set **Item** to `SIM-1`, type 11.1 in **Value** and press **Publish**. REQ-1 is "Verified" again.
5. Set **Viewing as** to `Outside partner (public)`. Items above that level are withheld. Press **Verify audit log**.

## What it does

| Part | What it does |
|---|---|
| Requirements | Each limit, its status and the reason |
| Publish new version | Records a figure and a note, linked to the current version of each input of the last one |
| Check an AI agent claim | Judges a sentence against the record, at the viewer's level |
| Thread | The versions behind one requirement, back to their inputs |
| Items and versions | Owner, current figure, inputs and access level |
| Audit log | The latest 12 entries, and a check of the hashes |

## Why it is built this way

- **Status is worked out on each load from the links, not typed in.** A new model version turns the evidence built on the old one stale. The limit: a new result is just a number a person types. No simulation runs, and whoever can see an item can publish to it.
- **Each version's hash covers the hashes of its inputs.** **Verify audit log** recomputes the version hashes and the log chain. Nothing is signed. It does not cover the item records, such as title, owner or access level, or notice that the newest log lines were deleted.
- **The claim check is plain rules, not a model.** It does not read the meaning: "REQ-1 is NOT verified by SIM-1" is answered "Supported". A figure is compared only when it is in the requirement's own unit. One claim is judged against one requirement, even when the sentence names two.
- **The server filters by access level before it sends.** Titles and figures of items above the chosen level are left out of the replies. The ids and levels of hidden items are still listed, and the visitor picks the role, so this shows the rules and is no real protection.

![The thread behind a requirement after its design model was replaced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engineering-data-thread/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| S[Go server]
  S --> R[Status, hash and claim rules]
  S -->|pgx| D[(PostgreSQL: items, versions, links, audit)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go with the standard library's `net/http` |
| Data | PostgreSQL 15 through `pgx`; lineage is one recursive query |
| Page | HTML, CSS and plain JavaScript, embedded in the binary |
| Tests | Go's `testing` package against a real PostgreSQL |
| Container | Docker image that carries its own PostgreSQL |

## Run it

Needs Go 1.22 or later and a PostgreSQL database that holds nothing you want to keep: the tests empty the tables.

```bash
export DATABASE_URL="postgres://USER:PASSWORD@localhost:5432/DBNAME?sslmode=disable"
go test ./...
go run .
```

Then open http://localhost:8080. `PORT` changes the port.

## Technical details

- **Privacy:** there is no sign-in and no per-visitor data. Visitors of one server share the record, and each claim checked is written to the audit log.
- **Writes:** a PostgreSQL advisory lock lets one writer in at a time, so two publishes cannot fork the log chain. The SQL takes its values as parameters.
- **Limits:** the demo stops publishing at 200 versions and stops checking claims at 500 log entries. **Reset sample data** starts over, for everyone.
- **Data:** eight seeded items. A figure must be above 0 and at most one billion, and a note at most 200 bytes. File addresses are made up; no file is uploaded or stored.
- **Container:** without `DATABASE_URL` it starts its own database, which is emptied on restart. With it, the data stays.
- **Tests:** they cover staleness, lineage, hash and log edits, claim checks and access levels. Without `DATABASE_URL` they are skipped.
- **Not included:** branching and merging, digital signatures, file upload, a graph database.
