# customer-environment-operator

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://customer-environment-operator-demo.tanglement.dev

![customer environments screen](docs/screenshot.png)

A software company gives each customer its own isolated copy of the platform, keeps one large database underneath it, and ships changes to both every day. This demo creates, resizes and removes those customer environments, plans a database change that does not stop the product, and shows where a deploy pipeline loses time and money. The cluster is simulated and all data is invented.

## Try it

1. Press **Reset sample data**. Three customers are **Ready** on three nodes.
2. Type `acme-labs` in **Customer name**, leave **Size** at medium and press **Create or resize**, then **Reconcile one step**. The new row reads **Out of sync**, next: create network policy. Press **Reconcile until settled** and it turns **Ready** with three pods on three nodes.
3. Press **Fail this node** on node-a, then **Reconcile until settled**. The other nodes cannot hold everything, so one customer shows **Pending pods** with the reason. Press **Repair this node** and **Reconcile until settled** again.
4. Open **Database changes**, keep "Widen a column from int to bigint" and press **Plan change**. One statement stalls writes for 4.1 h and does not fit on disk. The staged plan stalls them for 6.1 s and fits.
5. Open **Deploy pipeline**, tick all four boxes and set **Test shards** to 4. Commit to promoted falls from 46 min to 13.8 min, and monthly runner cost from $618 to $193.

## Why it is built this way

- A reconcile loop, not a create script. The same code creates a customer, repairs a network policy deleted by hand and moves pods off a lost node, and it is safe to run again.
- Removal walks the creation order backwards and snapshots the database before dropping it, so a mistaken removal can be undone.
- Every schema change is shown beside its staged version with the lock each step takes, because a short lock queued behind one long query stalls everyone behind it.
- The pipeline total is the longest chain of dependent stages, so speeding up a stage off that chain is shown to change nothing.

## Technical details

- Go 1.22, standard library only. One static binary serves the JSON API and a single HTML page.
- `cluster.go` is the reconciler and the pod scheduler, `schema.go` the PostgreSQL lock and duration model, `pipeline.go` the critical path and cost.
- Tests cover creation order, snapshot before drop, node loss without overbooking, drift repair, resizing, staged plans, disk headroom, the critical path and the HTTP errors. CI runs `gofmt`, `go vet` and `go test -race`.
- State is in memory, shared by visitors and reset on restart.
- Durations, sizes and prices are a fixed model, not measurements.
- Not included: a real cluster or cloud account (the Terraform and manifests are shown, not applied), a real database, sign-in.

```sh
docker build -t customer-environment-operator . && docker run -p 8080:8080 customer-environment-operator
```
