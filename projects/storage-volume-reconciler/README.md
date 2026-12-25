# Storage volumes from a written list

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://storage-volume-reconciler-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Teams that train models need shared storage, and someone has to set up the volumes, keep them as
asked and find out why one is slow. This app takes a written list of volumes, makes two simulated
storage systems match it, and reports problems, some with a suggested edit to the list.

**Live demo: [storage-volume-reconciler-demo.tanglement.ai](https://storage-volume-reconciler-demo.tanglement.ai)**

The storage systems, volumes and load figures are invented.

![The plan and the two storage systems](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-volume-reconciler/docs/main.webp)

## Try it

The demo is shared by all visitors.

1. Press **Reset demo**, then **Reconcile**. The empty systems get five volumes.
2. Press **Delete export of dataset-text** and read the plan, then press **Reconcile**. Try **Shrink quota of ckpt-train-a** and **Leave an orphan volume** the same way. The orphan is deleted by **Reconcile and prune orphans**, not by plain **Reconcile**.
3. Read the telemetry section. Two checkpoint writers fill the fast system's bandwidth and latency rises. Press **Apply the fix to the manifest**, then **Reconcile** to send the cap.
4. Press **Fill dataset-text**. A finding proposes a larger quota for that volume.

## What it does

| Part | What it does |
|---|---|
| Manifest | The wanted volumes as editable text, loaded with a button |
| Plan | The actions the app would take, and the button that applies them |
| Drift | Buttons that change a system behind the app's back |
| Backends | Each system's volumes, quotas, exports and speed caps |
| Telemetry and diagnosis | Invented load per volume and findings, some with a suggested edit |

## Why it is built this way

- **The plan is a fresh comparison.** It reads what each system reports and compares it with each valid claim in the list.
- **The simulated systems refuse some requests.** One refuses to create or grow a volume past its capacity, the other allows double that. One has no speed caps.
- **Orphans are kept on apply.** A volume whose name is in no claim is reported, and plain **Reconcile** keeps it.
- **A fix is an edit to the list.** A suggested patch changes the wanted state, which you can read before applying.

![A saturation finding with a suggested speed cap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-volume-reconciler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[HTTP API in Go]
  S --> M[Wanted volumes]
  S --> P[Plan and apply]
  M --> P
  P --> D[Driver interface]
  D --> N[Two simulated storage systems]
  N --> T[Telemetry and diagnosis]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go standard library |
| Page | One HTML file with its script, built into the binary |
| Storage | Simulated, in memory |
| Metrics | A text page at `/metrics` |

## Run it

Needs Go 1.22 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/storage-volume-reconciler
go run ./cmd/vrec   # then open http://localhost:8080
```

## Technical details

**Limits.** No real storage system is contacted. A driver for one would implement the `Driver` interface in `internal/vrec/driver.go`, and none is included. There is no sign-in, and state is lost on restart. Changes run when a button or call asks for them, not on a timer.

**Telemetry.** Load is generated from the volumes on the systems and each claim's kind of work: checkpoint writers burst, datasets read steadily.

**Known faults.** The page can stop updating after **Leave an orphan volume**, until the orphan is pruned, and after the larger quota from step 4 is applied. **Reset demo** clears both. One test and the eval command fail on that quota step.
