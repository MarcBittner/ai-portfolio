# Self-hosted CI Upgrade Preflight

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://self-hosted-ci-upgrade-preflight.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Some companies run their build server inside their own network, where the vendor cannot log in
and look. This app checks an upgrade before it starts. When one has already failed, it separates
the few real causes from everything that is red only because something else broke.

**Live demo: [self-hosted-ci-upgrade-preflight.demo.tanglement.ai](https://self-hosted-ci-upgrade-preflight.demo.tanglement.ai)**

All clusters, logs and services are invented.

![A failed upgrade: seven red workloads, three root causes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-hosted-ci-upgrade-preflight/docs/screenshot.png)

## Try it

1. The page opens on **Regulated bank, failed upgrade**. Seven workloads are red. The left panel says to take a database backup first, then names three root causes with the log line and the next step for each.
2. Under **Helm values**, press **Load the fixed values**, then **Check these values**. The answer lists what was cleared and what still needs a person. The check table moves from 5 to 7 of 9.
3. Choose **Every check passes, still failing**. The top line reads "0 root causes, 1 unexplained". The app does not guess. It asks for the support bundle, which you can open at the bottom of the page.
4. Open **Ship a service into the bundle** and press **Run release gate**. Four of six checks fail. Press **Load the fixed manifest** and all six pass.

## Screens

| Screen | What it does |
|---|---|
| Preflight an upgrade | Four sample clusters: root causes, nine checks, the reported rollout, a Helm values editor, an operator note and a support bundle |
| Ship a service into the bundle | Checks a product team's service for things that only break at a customer |
| Eval | Runs thirteen known faults and shows the expected and actual answer for each |

**Reset sample data** puts every screen back to its starting text.

## How the AI is kept honest

- **Code decides, the model only writes.** The checks and root causes come from Go code. **Write it with the model** sends those facts to a model and asks for a short note.
- **Safety steps do not depend on the model.** Failed checks that no broken workload points to, such as an old backup, are put at the top of the note by code.
- **Unsupported replies are dropped.** A reply is replaced by the built-in note if it has a number that is not in the facts, or a risk word such as "leak" or "breach" that is not there.
- **A cause needs two kinds of evidence.** The log must match a pattern, and the matching check on the cluster must have failed. Otherwise the failure stays unexplained.
- **It works without a model.** The built-in note appears, and the page says why.

![Values checked again: what was cleared and what still needs a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-hosted-ci-upgrade-preflight/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|cluster and values| S[Go HTTP server]
  B -->|service manifest| G[Release gate]
  S --> C[Nine checks]
  D[Sample clusters in code] --> C
  C --> R[Root cause analysis]
  R --> P[Report and support bundle]
  R -->|facts| M[Model gateway, optional]
  M --> V[Number and risk word guard]
  V --> N[Operator note]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library `net/http`, one binary |
| Page | One HTML file with plain JavaScript, embedded in the binary |
| Input files | YAML, read with `gopkg.in/yaml.v3` |
| AI | Any OpenAI-compatible gateway, optional |
| Tests | Go tests and the thirteen-case eval |

## Run it

Needs Go 1.22 or newer. No account or key.

```bash
cd projects/self-hosted-ci-upgrade-preflight
go test -race ./...
go run ./cmd/preflight eval     # exits 1 if any case is wrong
go run ./cmd/preflight          # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to get notes written by a model. Set `PORT` to change the port.

## Technical details

- **Privacy:** the server stores nothing. Your edits stay in your browser page and are sent only to be checked. The note uses the sample cluster, never your edited text. Passwords, tokens and secrets are masked in the support bundle.
- **Checks:** upgrade path, Kubernetes version, images in the private mirror, object store certificate, storage class, pod security, free memory, backup age and telemetry address. See `internal/preflight/checks.go`.
- **Root causes:** `rootcause.go` holds a fixed map of which of eight workloads waits for which. A failed workload is a root if its log matches a failed check, or if nothing it waits for is failing.
- **Input limits:** a values file or manifest can be up to 8,000 bytes. Errors name the line.
- **Data:** the clusters are written in `samples.go`. A real version would collect these facts with a read-only job inside the customer's cluster.
- **Tests:** the eval injects faults into a healthy install, with the answer written first. Two cases must stay unexplained. This checks the logic, not coverage of real clusters.
- **Not included:** no live cluster and no real `helm` run. Editing values does not roll anything out, so the root cause panel keeps showing the recorded failure.
