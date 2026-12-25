# Repair a cluster of tool servers, with code checking each fix

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mcp-fleet-control-plane.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A company hosts tool servers for several customers, and a machine or a whole zone can stop at any time. This app shows what broke, lets a language model suggest one fix, and has code try the fix on a copy before a person approves it.

**Live demo: [mcp-fleet-control-plane.demo.tanglement.ai](https://mcp-fleet-control-plane.demo.tanglement.ai)**

The customers, servers and incidents are all invented.

![A zone outage with the stranded servers and a proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mcp-fleet-control-plane/docs/main.webp)

## Try it

1. Open the page. The incident "Zone c loses power" is loaded and shows 4 problems, two of them server copies with nowhere to run.
2. Press **Ask copilot** and wait, up to a minute if the model is small. You see the proposed action, who wrote it and the checker's verdict.
3. Press **Use rule planner**, then **Approve and apply**. The action appears under **Audit log** and the page reads "All instances placed, no problems."
4. Press **Reset**, then **Unknown node**, **40 replicas** and **Drain busiest node**. In this incident the checker refuses each one and says why.
5. Open the **Eval** tab for the scored incidents, and **Export** for the Nomad jobs and Terraform built from the placement when you open it.

## What it does

| Part | What it does |
|---|---|
| Incident | Ten ready incidents: node loss, zone outage, tenant isolation, scaling and patching |
| Cluster | Shows 12 nodes in 3 zones, what runs on each and the problems found |
| Copilot | Proposes one of five actions: drain, pause, scale, isolate or do nothing |
| Audit log | Lists the actions you have approved |
| Eval | Runs the rule planner on the incidents and tries good and bad proposals |
| Export | Writes Nomad job files and a Terraform node map |

## How the AI is kept honest

- **Code judges a proposal before you can approve it.** The action is applied to a copy, then the copy is checked. It is refused if it is invalid, fails to reduce a broken cluster's problem count, breaks a clean one, or moves, starts or stops more than 8 instances. The limit: the checker counts problems, not their weight. It accepts pausing a top priority server if that lowers the count.
- **A bad model answer gives way to the rule planner.** If the reply has no action, the checker refuses it, or the model cannot be reached, the page says so and shows the planner's action. The limit: only the first line the parser takes as an action is read.
- **The model sees a short summary.** It gets the incident log, down and cordoned nodes, up to six problems and the workload list, and no other cluster data. The limit: further problems reach it only as a count.
- **The server replays your approvals each time.** The browser sends the incident and the approved actions, and they are judged again, at most 12 of them. The limit: approval is a button in the browser, so it records no person, and a reload clears it.

![The checker refusing a wrong proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mcp-fleet-control-plane/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server]
  S --> C[fleet: placement and checks]
  S --> R[rule planner]
  S -->|LLM_GATEWAY_URL| M[Model gateway]
  M --> J[judge on a copy]
  R --> J
  S --> X[export: job and node files]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | HTML, CSS and plain JavaScript built into the program with `embed` |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, if you have one |
| Storage | None; state is rebuilt from the request |

## Run it

Needs Go 1.22 or newer.

```bash
go test ./...
go run ./cmd/fleetplane eval
go run ./cmd/fleetplane   # then open http://localhost:8080
```

Without `LLM_GATEWAY_URL` the rule planner answers. `PORT` changes the port.

## Technical details

- **Placement:** when a node fails, instances on other nodes stay put. A new one needs a node with room that holds no other copy of the same server, and dedicated customers do not share. Ties go first to a zone with fewer copies.
- **Rule planner:** fixes isolation first, then drains cordoned nodes. For copies with no place it shrinks a requested scale-up or pauses a workload.
- **Export:** the files are text to read or copy. The app does not run them or connect to a real cluster.
- **Data handling:** nothing is saved. The model call carries an id read from the request headers or the connection.
- **Not included:** sign-in, real nodes, live metrics.
