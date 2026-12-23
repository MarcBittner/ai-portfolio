# Chain node upgrade gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://chain-node-upgrade-gate-demo.tanglement.dev

![A rollout that reported success while every read was stale](docs/screenshot.png)

A team that runs its own blockchain nodes upgrades them often. A new version can answer every request and still serve old or wrong data, so an ordinary health check lets it reach every node. This demo upgrades six nodes twice over, once with that ordinary check and once with checks that look at the chain, and shows what users would have been served. The fleet and all the data are invented.

## Try it

1. Open the page. **Release** reads *v1.15.0 that stops importing blocks* and **Health gate** reads *Web check: RPC answers*. The rollout says **completed**, and **Worst share of reads with wrong data** says **100%**.
2. Set **Health gate** to *Chain checks*. The outcome is **rolled back** at batch 1 of 4, with 0% wrong reads and no node left on v1.15.0.
3. Drag the slider under **Fleet at check** to 3. `rpc-0` still answers, but it is 30 blocks behind and **held out** of traffic.
4. Set **Release** to *v1.15.0 that computes blocks differently* and **Health gate** to *Web check: RPC answers*. Height and peers look normal, **Block hash** reads **differs**, and **Indexed blocks to redo** is above zero.
5. Click **Prometheus rules built from the same limits as the gate** to read the alerts.

## Why it is built this way

- Block height, peer count and block hash are part of health. A frozen or forked node has no error rate to alert on.
- A node must pass three checks in a row before it gets traffic. One lucky answer just after a restart proves little.
- The simulation, the Kubernetes readiness probe and the alert rules share one set of limits, and a test fails if the committed rules drift.
- The canary is one node and at most two restart at once, so at least four of six keep serving.

## Technical details

- Go 1.22, standard library only. One static binary serves the page and `GET /api/run?release=&gate=`.
- `gate probe --rpc URL --reference URL` checks an Ethereum-compatible node over JSON-RPC (`eth_blockNumber`, `eth_syncing`, `net_peerCount`, `eth_getBlockByNumber`) and exits 0 only if it passes. With `--listen :9100` it serves Prometheus metrics instead.
- `deploy/statefulset.yaml` uses the probe as a readiness check, with a partitioned rolling update and a disruption budget. `deploy/alerts.yaml` holds the alert rules.
- Tests cover every release against both gates, the probe against a fake JSON-RPC server, the rules file and the API. CI runs `go vet` and `go test -race`.
- The rollout in the page is a simulation and is the same on every run. The probe has been tested against a fake server, not a live chain. The Kubernetes file has not been applied to a cluster, and in it the rollback and the next batch are manual steps. There is no sign-in.

```sh
docker build -t chain-node-upgrade-gate . && docker run -p 8080:8080 chain-node-upgrade-gate
```
