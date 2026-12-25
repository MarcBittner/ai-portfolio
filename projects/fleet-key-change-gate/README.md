# Will this Terraform change cut off sensors in the field?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fleet-key-change-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
[![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io/)

Sensors in customers' networks log in to the cloud with a key. A small change to the cloud setup can
replace that key, and then they are locked out. This app reads the planned change before it runs,
names the sensors it would cut off, and shows the safe order.

**Live demo: [fleet-key-change-gate-demo.tanglement.dev](https://fleet-key-change-gate-demo.tanglement.dev)**

The sensors, customers and records are invented.

![The refused plan and the live fleet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-key-change-gate/docs/main.webp)

## Try it

1. Read the verdict for the rename plan: 41 of 60 sensors at 5 customers. Press harbor-07 in the list to see why a new user name replaces a key.
2. Press **Show me on the live fleet**, then **Apply the plan as written**. Sensors are refused with 401 and alerts fire, while the list **What the cluster says** stays green.
3. Press **Send enrolment codes**, then **Stop the gateway for 20 seconds**. Within about a minute the **Evidence ledger** shows which records came late and which are lost.
4. Press **Reset the fleet**, wait for "Healthy", and press **Add the new keys**. After about 30 seconds press **Remove old keys**. It is refused because of two sensors. Press **Give it the key by hand** and **Wake it**, wait about 12 seconds, and press **Remove old keys** again.
5. Under **Take it with you**, open the change record. Then press **Check your own plan** to judge your own plan file. Add your own fleet list, or the sample list is used.

## What it does

The main parts of the page are these.

- **Plan verdict:** each changed resource, who uses it, and whether they can get the new key by themselves.
- **Live fleet:** 60 simulated sensors that send signed records, with alerts, a ledger of gaps and the safe order.
- **Take it with you:** Terraform for both steps, a CI step, alert rules, Kubernetes files and the change record.

A **3-minute tour** button leads through the same steps. One visitor at a time changes the fleet. After four minutes without a press on a button that changes it, the fleet goes back to healthy.

## Why it is built this way

- **Two applies, with proof in between.** In the sample, removing the old keys is refused while two sensors have not moved to their new ones. The limit: a sensor missing from the list can only be suspected.
- **Two sources for who uses a key.** Inside the cluster, the references in the plan show it. Outside, the fleet list does. For a replaced access key that nothing in the plan reads and no list entry names, the tool asks a person to confirm. The limit: it has login rules for 17 resource types and judges the removal or replacement of other types when the fleet list names them.
- **One set of rules.** The command line, the page and the live fleet use the same Go code. In the page it is WebAssembly, because a plan file can hold secrets. The limit: the live fleet simulates key calls for some sample plans, not a real cloud.

![The removal of old keys refused because two sensors are not ready](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-key-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Terraform plan JSON and fleet list] --> G[Gate in Go]
  G --> UI[React page, WebAssembly]
  F[60 simulated sensors] -->|signed batches| W[Gateway]
  W --> L[(Evidence ledger in SQLite)]
  W --> M[Prometheus]
  G --> C[Control process]
  C --> W
  C --> UI
```

## Stack

| Layer | Choice |
|---|---|
| Gate and programs | Go, with `terraform-json` |
| Data | SQLite without a C compiler |
| Alerts | Prometheus |
| Page | React with TypeScript |
| Tests | Go tests and Vitest |

## Run it

Needs Go 1.27 and Node 22. Run from this folder. The build includes Prometheus, so the first one takes a few minutes.

```bash
go build -o bin/ ./cmd/fleet ./cmd/control ./cmd/keygate ./cmd/gateway
cd tools && go build -tags netgo,remove_all_sd -o ../bin/ github.com/prometheus/prometheus/cmd/prometheus && cd ..
bash web/wasm.sh
cd web && npm ci && npm run build && cd ..
BIN_DIR=bin bash start.sh   # http://localhost:8080
```

## Technical details

- **Processes:** the gateway, the sensors, Prometheus and the control process with the page. Sensors sign each batch with HMAC. The gateway holds at most two active keys per sensor and answers 429 when too many batches arrive at once.
- **Command:** the built `keygate` program takes a plan and a fleet list. It ends with 0 for pass, 2 for refused, 3 when a person has to confirm and 1 on an error, such as a file it cannot read.
- **Tests:** `go test ./...` covers the verdicts, the removal rule, the ledger, the signature check and an end-to-end run of the real processes.
- **Not included:** no AWS account or cluster is used. The change record is not an assessment. A restart gives a new fleet and an empty ledger.
