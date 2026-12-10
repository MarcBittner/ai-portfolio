# multicluster-placement-explainer

On a platform that spans several Kubernetes clusters in two clouds, the question developers keep asking is "why did my service land there, and why not here?" This planner places a service and answers that for every cluster.

**Live:** https://multicluster-placement-explainer.demo.tanglement.ai (synthetic fleet, nothing touches a real cluster)

## Try it in three minutes

1. The page opens on **comment-api**: 60 replicas across three clusters. Each cluster has a verdict. One scores second best and is still not picked, because it shares a region with the winner.
2. Press **Why not here?** on any cluster. A small model rewrites the reason in plain words. If it states a number or cluster the code did not compute, its text is thrown away and the page says so.
3. Pick **ads-billing** (card data) and **eu-messages** (data must stay in the EU) and see which clusters drop out, and why.
4. Pick **feed-ranker at 4x size**. It does not fit. The page lists the changes it tried that would make it fit.
5. Under **Drain a cluster**, drain `eks-usw2`: one service moves, and the GPU service has nowhere to go.
6. Press **Run the cases** to compare the planner with answers worked out by hand.

## Why it is built this way

- A developer can only act on a decision they can read, so every rejection carries the rule and the numbers.
- Code decides. The model only phrases facts the code produced, and the demo works with no model at all.
- Each copy is sized so that losing one cluster still leaves every requested replica running, and copies go to different regions where possible.
- A suggested fix is shown only after the planner has re-run with that change and placed the service.

## Technical details

Go, standard library only; one static binary in a distroless image.

- `internal/place`: hard filters (health, data residency, PCI scope, Kubernetes version, zones, latency, GPU, CPU and memory under an 80% ceiling), then a score out of 100 (latency 40, headroom 25, cost 20, datastore locality 15), then region spread. Drain replays all services and books capacity as it goes.
- `internal/llm`: client for the shared model gateway (`LLM_GATEWAY_URL`) with a check on numbers and cluster names, and a labelled template fallback.
- API: `GET /api/state`, `POST /api/place`, `POST /api/drain`, `POST /api/explain`, `GET /api/eval`, `GET /health`.

Limits: a single decision is made against current usage, not a reservation; scoring weights are fixed; pod-level bin packing within a cluster is not modelled.

```bash
go test ./...
go run . eval
go run .          # http://127.0.0.1:8080
```
