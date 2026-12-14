# gke-realtime-relay-capacity-ts

Capacity and rollout planner for a Node and TypeScript real-time media relay running on Kubernetes (GKE) in several Google Cloud regions.

**Live:** https://gke-realtime-relay-capacity-ts.demo.tanglement.ai. Traffic, regions and sizes are synthetic and nothing touches a real cloud.

## Why this fits a Kubernetes, Node and TypeScript role on real-time infrastructure

A backend that relays billions of audio, video and game-stream minutes has to scale on Kubernetes without cutting live sessions. This demo works the problems that role owns:

- Per-region pods and GKE nodes sized from peak concurrent streams, with the HPA keyed to an `active_streams` metric the Node relay exports.
- Region-loss and zone-loss headroom: survivors must absorb the lost region at 85% load.
- A p99 media-path budget per market, checked against the serving region.
- Rolling-update drain: `terminationGracePeriodSeconds` and a preStop hook that stops accepting new sessions first.
- Launch-day spike: a tick simulation of HPA sync time plus pod start time against a stream ramp.
- Generated Deployment, HPA (autoscaling/v2), PodDisruptionBudget, UDP LoadBalancer Service, the `gcloud` node-pool command and the TypeScript metrics endpoint.

## Try it

1. **Launch day** passes every gate. Open the manifests tab and read the HPA and drain settings.
2. **Cost-cut proposal** is blocked: a two-zone region, a 30 s drain, no region-loss headroom, and a CPU quota that is too small.
3. **Tight latency** is blocked on the p99 budget and on autoscaling that is too slow for the ramp. Lower the pod start time or the ramp and press Check the plan.

## Technical details

- TypeScript on Node 22, no framework. `src/model.ts` holds the capacity rules, `src/emit.ts` the manifests (validated by parsing them in the tests), `src/sim.ts` the spike simulation.
- All verdicts come from tested rules; no model is involved.
- `npm test` builds and runs `node --test` (7 tests).
