# Self-hosted CI Upgrade Preflight

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://self-hosted-ci-upgrade-preflight.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Some companies run their build server inside their own network, where the vendor cannot log in
and look. This app checks an upgrade before it starts. When one has already failed, it separates
the few real causes from the ones that are red only because something else broke.

**Live demo: [self-hosted-ci-upgrade-preflight.demo.tanglement.ai](https://self-hosted-ci-upgrade-preflight.demo.tanglement.ai)**

All clusters, logs and services are invented.

![A failed upgrade: seven red workloads, three root causes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-hosted-ci-upgrade-preflight/docs/screenshot.png)

## Try it

1. The page opens on **Regulated bank, failed upgrade**. Seven workloads are red. The left panel says to take a database backup, then names three root causes with the log line and the next step for each.
2. Under **Helm values**, press **Load the fixed values**, then **Check these values**. The answer lists what was cleared and what still needs a person. The check table moves from 5 to 7 of 9.
3. Choose **Every check passes, still failing**. The top line reads "0 root causes, 1 unexplained". The app does not guess. It says to send the support bundle, which you can open at the bottom of the page.
4. Open **Ship a service into the bundle** and press **Run release gate**. Four of six checks fail. Press **Load the fixed manifest** and six of six pass.

## Screens

| Screen | What it does |
|---|---|
| Preflight an upgrade | Four sample clusters: root causes, nine checks, the reported rollout, a Helm values editor, an operator note and a support bundle |
| Ship a service into the bundle | Checks a product team's service for things that only break at a customer |
| Eval | Runs thirteen written cases and shows the expected and actual answer for each |

**Reset sample data** restores the starting text.

## How the AI is kept honest

- **Code decides, the model only writes.** Go code produces the checks and root causes. **Write it with the model** sends those facts and asks for a short note.
- **The backup warning comes from code.** A failed check that no broken workload points to is put at the top of the note, before anything the model wrote.
- **Some unsupported replies are dropped.** The built-in text replaces a reply that has a number missing from the facts, or a risk word such as "leak" that is not there. Other wrong sentences can pass.
- **A named root cause needs two matches.** The log must match a pattern, and the matching check on the cluster must have failed. A failing workload with no match, and nothing failing before it, is shown as unexplained.
- **It works without a model.** The built-in text appears, and the page says why. A silent gateway takes up to a minute to give up.

![After the fixed values: three root causes, and 7 of 9 checks pass](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-hosted-ci-upgrade-preflight/docs/detail.png)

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
  R -->|built-in text| N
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

- **Privacy:** the server keeps no visitor data. Your edited text is sent only to be checked. The note uses the sample cluster, not your text. A note request passes your IP address to the model gateway as a visitor id.
- **Support bundle:** cluster facts, workload states and logs, findings and the values file. The rest of a line that names a password, token, secret or key is masked, as are passwords in URLs. A secret split over lines, or under another name, is missed.
- **Checks:** upgrade path, Kubernetes version, images in the private mirror, object store certificate, storage class, pod security, free memory, backup age and telemetry address.
- **Release rules:** the supported Kubernetes range, the required stop and the memory need are written in `model.go`. Check them against the vendor's upgrade guide before trusting them.
- **Telemetry address:** judged by its form only. Short names, private IP addresses and names ending in `.internal`, `.svc` or `.svc.cluster.local` count as internal.
- **Root causes:** `rootcause.go` holds a fixed map of which of eight workloads waits for which. A workload that waits on a failed one is listed under it unless its own log matches a failed check. It may still have a second fault, so check again after the fix.
- **Input limits:** a values file or manifest can be up to 8000 bytes. Errors in the YAML name the line.
- **Data:** the clusters are written in `samples.go`. A real version would collect them with a read-only job in the customer's cluster.
- **Tests:** the eval checks the logic on written cases, not coverage of real clusters.
- **Not included:** no live cluster and no real `helm` run. Edited values are not rolled out, so the root cause panel keeps the recorded failure.
