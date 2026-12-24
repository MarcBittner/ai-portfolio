# Customer Environment Operator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://customer-environment-operator-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
![HTML](https://img.shields.io/badge/HTML-E34F26?logo=html5&logoColor=white)

Some software companies give each customer a separate copy of the product, with its own
database. This demo creates, repairs and removes those copies. It also plans changes to one
very large example table without a long stop, and shows which steps make a release slow.

**Live demo: [customer-environment-operator-demo.tanglement.dev](https://customer-environment-operator-demo.tanglement.dev)**

The cluster is simulated and all data is invented.

![Four customers on three nodes, one node down, and one pod waiting with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-environment-operator/docs/main.webp)

## Try it

1. Press **Reset sample data**. Type `acme-labs` in **Customer name**, leave **Size** at medium and press **Create or resize**, then **Reconcile one step**. Only the namespace exists. Press **Reconcile until settled** and the customer turns **Ready**.
2. Press **Fail this node** on the first node, then **Reconcile until settled**. The other two cannot hold everything, so one customer shows **Pending pods** with the reason. Press **Repair this node** and reconcile again.
3. Press **Delete policy by hand** on any customer. It reads **Out of sync**. The next reconcile puts the policy back.
4. Open **Database changes**, keep **Widen a column from int to bigint** and press **Plan change**. One statement stalls writes for 4.1 h and does not fit on disk. The safe steps stall them for 6.1 s and fit.
5. Open **Deploy pipeline**, tick all four boxes and set **Test shards** to 4. **Commit to promoted** falls from 46 min to 13.8 min.

## Screens

| Screen | What it does |
|---|---|
| Customer environments | Nodes, customers and pods, with a log of what the operator did and the code for each customer |
| Database changes | Six changes to a 1.8 TB table, each as one statement and as safe steps |
| Deploy pipeline | Seven stages, with the total time, runner minutes and monthly cost before and after |

## Why it is built this way

- **One loop does the work.** The same step function creates a customer, resizes it, repairs a deleted policy and moves pods off a lost node. Each step first looks at what the customer already has, so another pass over a settled customer changes nothing.
- **Removal keeps the data.** It walks the creation order backwards, and takes a final database snapshot before it drops the database.
- **A pod that does not fit says why.** The scheduler never books more CPU than a node has. It spreads one customer's pods over the nodes first.
- **A short lock can still stop the product.** A lock request waits behind the longest running query, and all other traffic waits behind the request. The plan adds that wait to every blocking step, and the safe steps give up after 2 seconds.
- **The slowest chain sets the total.** The pipeline shows in red the stages that decide the finish time. Speeding up any other stage saves runner minutes, not waiting time.

![The same database change in one statement and in five safe steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-environment-operator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> S[Go HTTP server]
  S --> C[Simulated cluster in memory]
  C --> R[Reconcile pass]
  R -->|one step per customer| C
  S --> D[Schema change planner]
  S --> P[Pipeline schedule]
  S --> M[Manifest text for one customer]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | one HTML file, built into the binary with `embed` |
| State | in memory, behind a mutex |
| Tests | the Go `testing` package, including the HTTP routes |

## Run it

Needs Go 1.22 or newer. There is nothing else to install.

```bash
go vet ./...
go test ./...
go run .   # opens on port 8080
```

## Technical details

- **Simulated:** no cloud account and no cluster is touched. **Show code** prints Terraform and Kubernetes text that describes one customer, and nothing applies it.
- **Planner figures:** they are worked out from an invented events table: 1,800 GB, 4.2 billion rows, 900 writes a second, and fixed scan and rewrite speeds in `schema.go`. Treat them as a comparison, not a forecast for your database.
- **Pipeline figures:** stage minutes and prices are constants in `pipeline.go`. Each test shard adds 1.5 minutes of setup.
- **Limits:** up to 8 customers, 12 test shards and a longest query of 3600 seconds.
- **Data:** all visitors share one cluster. A restart or **Reset sample data** restores it.
- **Tests:** they cover creation order, the snapshot before removal, a lost node and its recovery, drift, resizing, all six schema changes and the pipeline total.
- **Not included:** sign-in, a real Kubernetes controller and a live database connection.
