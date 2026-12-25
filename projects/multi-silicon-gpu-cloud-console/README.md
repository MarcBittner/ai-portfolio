# One console for GPU clusters across providers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-silicon-gpu-cloud-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company that rents out AI computing has GPU machines at several providers and in its own site, and idle ones cost money. This app shows them as one fleet, lends out idle machines, takes them back for a large job, and turns many hardware alerts into a few problems.

**Live demo: [multi-silicon-gpu-cloud-console.demo.tanglement.ai](https://multi-silicon-gpu-cloud-console.demo.tanglement.ai)**

The clusters, usage, prices, buyer and people are invented.

![The fleet of four clusters with what each machine is doing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-silicon-gpu-cloud-console/docs/main.webp)

## Try it

1. Open the page. The tiles show 4 clusters with 144 GPUs, and the pager section reads 94 raw alerts grouped into 3 problems.
2. Press **Sell idle GPUs**. A table lists the machines rented to a simulated buyer. The broken machine and the site with restricted data are not in it.
3. Press **Find me GPUs** for the request already typed. It says which rented machines to take back. Press **Take them back**, then the run button that appears.
4. Press **Try restricted data**. Only the site the data is not allowed to leave fits.
5. Press "Cordon node" on a paging alert, then **Draft the customer update**. Then press **Try to open another company's cluster**, which answers not found.

## What it does

| Part | What it does |
|---|---|
| See the whole fleet | Each cluster, its machines and their use over four days |
| Sell the idle hours | Offers idle machines on a simulated marketplace and takes them back |
| Ask for GPUs in plain words | Takes a request for H100 or A100 GPUs in a sentence |
| A quieter pager | Groups alerts by machine, with a likely cause, advice and a customer update |
| One login, strict walls between customers | Switches between people with different roles and shows an audit log |

## How the AI is kept honest

- **Code, not the model, decides where a job goes.** For a job, the model only turns your sentence into a GPU type, count, hours and dataset. The limit: the fixed checks below can still let a wrong reading through, so read the line above the table.
- **A model's reading is checked against your words.** The GPU type must appear and the dataset must match a plain text match. The limit: swapped numbers pass, and the fixed rules that take over are not checked this way.
- **A model draft is screened for new numbers.** Its runs of digits must be in the facts, and it must name the machine or cluster and end with a full stop. The limit: numbers split by commas, written as words or in other scripts can pass, and meaning is not checked.
- **Another company's cluster is not found.** A cluster is looked up inside the signed-in person's company. The limit: sign-in is a list of people to pick from, so this shows the rule and is not real security.

![A request that needs rented machines taken back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-silicon-gpu-cloud-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser console] --> S[Go server]
  S --> A[authz: signed tokens and roles]
  S --> F[fleet: offers, placement, alerts]
  S --> M[assist: model calls and checks]
  F --> K[kube: client and in-memory API]
  M -->|LLM_GATEWAY_URL| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | TypeScript compiled to one script, built into the program with `embed` |
| Cluster API | An in-memory server with node and `batch/v1` Job paths |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, if you have one |

## Run it

Needs Go 1.22 or newer and Node with npx.

```bash
go test ./...
npx -y -p typescript@5.6.3 tsc --strict --target es2020 --lib es2020,dom cmd/fleetconsole/web/app.ts
go run ./cmd/fleetconsole   # then open http://localhost:8080
```

Without `LLM_GATEWAY_URL` fixed rules read requests and write updates. `PORT` changes the port.

## Technical details

- **Selling:** selling cordons and taints the node. Taking it back clears both, including a cordon someone else set meanwhile.
- **Cost:** counts the hours needed to copy data to the cluster. Later bookings are not checked.
- **Alerts:** one problem per machine, with the cause picked by fixed rules from its signals.
- **Roles:** admins hold each permission. Operators run jobs and cordon. Researchers run jobs. Finance sees spend and the audit log.
- **State:** each browser gets its own copy of the demo in memory, and old copies are dropped. There is no database.
- **Not included:** real clusters, a real marketplace, a real identity provider and money.
