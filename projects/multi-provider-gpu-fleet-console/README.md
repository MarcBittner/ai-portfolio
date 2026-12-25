# GPU fleet console for several providers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-provider-gpu-fleet-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A lab that rents graphics processors (GPUs) from several companies pays for many that sit
idle. This app shows them on one screen, rents out the idle hours, and takes them back when
a training job needs them.

**Live demo: [multi-provider-gpu-fleet-console.demo.tanglement.ai](https://multi-provider-gpu-fleet-console.demo.tanglement.ai)**

The clusters, prices, buyer, customers and alerts are invented. No real GPUs or money move.

![The fleet on one screen with each node's state](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-provider-gpu-fleet-console/docs/main.webp)

## Try it

1. The page opens as the platform lead. Press **Sell idle GPUs**. Idle nodes are rented to a pretend buyer. The broken node and the restricted site are left out.
2. Press **Find me GPUs** with the sentence already in the box. The answer says which two rented nodes to take back. Press **Take them back**, then the button that starts the job.
3. Press **Try restricted data**. Only the lab's own site can take it.
4. In the alert list, press **Cordon node**, which stops new work landing there, then **Draft the customer update**.
5. Press **Try to open another company's cluster**: the reply is "not found". Then pick Dana (finance) at the top and press **Sell idle GPUs** to be refused.

## What it does

| Part | What it does |
|---|---|
| See the whole fleet | The lab sees 18 nodes of 8 GPUs in four clusters, with use over four days |
| Sell the idle hours | Lists eligible idle nodes for rent, and takes them back |
| Ask for GPUs in plain words | Reads a sentence, gives a verdict per cluster and runs the job |
| A quieter pager | Groups raw alerts by node, with advice |
| One login, strict walls between customers | Roles per person, an audit log and recent write requests to the clusters |

## How the AI is kept honest

- **The model reads, code decides.** It turns your sentence into a GPU type, count, hours and dataset. Placing, selling and recalling are fixed code. The limit: a wrong reading that passes the check below is used.
- **A reading must be backed by your words.** The letters of the GPU type must appear, even inside a longer word, the count must match a run of digits in your text, and the dataset must match the code's own reading. Hours that match no run of digits become 8 or get the reading rejected. Which number is which is not checked.
- **A customer update is checked first.** A draft is replaced by a template if it names neither node nor cluster, has a run of plain digits that the facts lack, or does not end with a full stop. Cause and effect are not checked.
- **Another company's cluster looks absent.** The server looks a cluster up inside your organization. The limit: the demo lets you sign in as anyone listed.
- **A sale can be undone.** Selling cordons and taints a node, and taking it back clears both. A cordon set while it was rented would be cleared too.

When the model is off or its reading is rejected, fixed rules read the sentence. A plan on screen says which one read it.

![A plan asking to take two rented nodes back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-provider-gpu-fleet-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser console] --> S[Go server]
  S --> F[Fleet logic, one copy per visitor]
  F --> K[In-memory cluster API]
  S -->|optional| M[Chat completions endpoint]
  M --> C[Checks in code] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library |
| Console | TypeScript, compiled with `tsc` |
| Cluster API | A stand-in that takes node patches and `batch/v1` jobs |
| Sign-in | HMAC-signed tokens in place of an identity provider |
| AI | An optional chat completions endpoint |

## Run it

Needs Go 1.22 or later, and Node to compile the console.

```bash
go test ./...
cd cmd/fleetconsole/web
npx -p typescript@5.6.3 tsc --strict --target es2020 --lib es2020,dom app.ts
cd ../../..
go run ./cmd/fleetconsole      # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

- **Privacy:** a model request carries your sentence and the dataset names, or one alert's facts, plus a random session id.
- **Data:** state is held in memory, a private copy for each browser. The server keeps about 200 copies and drops the oldest.
- **Roles:** admin does everything listed. Operator can run jobs and cordon. Researcher can run jobs. Finance can see spend and the audit log. It is refused selling, running and cordoning, but can still reset the demo.
- **Selling rules:** a node needs 6 idle hours, and a booked one is offered only until an hour before its job.
- **Tests:** access rules, fleet actions, the checks on model answers and the API.
- **Not included:** real clusters, a real marketplace, a database and a real identity provider.
