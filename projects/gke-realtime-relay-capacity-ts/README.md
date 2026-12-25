# Relay capacity planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gke-realtime-relay-capacity-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A team that carries live audio, video and game streams has to add servers in several regions
without cutting people off. This app checks a rollout plan against region loss, updates and
traffic spikes, and writes the matching Kubernetes files.

**Live demo: [gke-realtime-relay-capacity-ts.demo.tanglement.ai](https://gke-realtime-relay-capacity-ts.demo.tanglement.ai)**

All traffic, quotas and round-trip times are invented. The region names are real Google Cloud ones, but nothing touches a real cloud.

![The planner showing a plan, its gates and the capacity table for each region](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gke-realtime-relay-capacity-ts/docs/main.webp)

## Try it

1. Open the page. It runs the **Launch day** plan for you and shows **All gates pass**.
2. Press **Cost-cut proposal**, then **Check the plan**. It is blocked by zones, zone loss, region loss, drain and CPU quota.
3. Press **Tight latency**, then **Check the plan**. It is blocked by latency and ramp. Most spike bars turn red.
4. Set **pod start (s)** to 25 and **ramp (streams/s)** to 800, then press **Check the plan**. Only latency still blocks it.
5. Under **Generated files**, open a region's YAML file and read the autoscaling and drain settings.

## What it does

| Part | What it does |
|---|---|
| Plan | Three sample plans and five knobs: p99 budget, drain grace, ramp, pod start time, region-loss headroom |
| Gates | Seven checks, each with pass or BLOCK and the reason |
| Capacity per region | Pods, autoscaler range, nodes and vCPU for each region |
| Latency by market | The closest serving region and an estimated p99 delay |
| Launch-day spike | A 300 second simulation of streams rising while new pods start |
| Generated files | A Deployment, autoscaler, disruption budget and UDP load balancer for each region, a node pool command for the first region, and a metrics endpoint in TypeScript |

The files are written for blocked plans too, so read the gates before using them.

## Why it is built this way

- **Rules give the verdict, not a model.** The gates are plain arithmetic in `src/model.ts`, so the same plan and knobs give the same answer. The limit: the arithmetic rests on fixed figures, such as 600 streams per pod and 3 pods per node, that nobody measured here.
- **Region loss is part of the size.** With headroom ticked, each region's autoscaler maximum is high enough to hold its own peak plus its share of another region's peak at 85% load. That gate then passes by construction. It fails when the box is off. It assumes lost traffic spreads in proportion to each region's peak.
- **The drain gate reads session length.** The grace period must cover the session length, capped at 600 seconds, and must not pass 900. The sample sessions can last 7200 seconds, so a passing plan can still cut long sessions.
- **The ramp gate counts the wait for new pods.** It adds 15 seconds of autoscaler sync to the pod start time and compares the streams arriving meanwhile with the smallest region's spare room. The spike chart is a separate, simpler simulation, so the two can disagree.
- **The knobs are range-checked on the server.** A number outside its range is refused with a message. The headroom box is only read as on or off, and zones, peaks and quotas cannot be edited.

![A blocked cost-cut plan with the reason for each failed gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gke-realtime-relay-capacity-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|POST /api/plan| S[Node server]
  S --> M[Capacity rules and gates]
  S --> P[Spike simulation]
  S --> E[Kubernetes file writer]
  A[Three sample plans] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, using the built-in `node:http` module, with no web framework |
| Page | One HTML file with its styles and script inline |
| Files | The `yaml` library writes the Kubernetes documents |
| Tests | `node:test`, run on the compiled output |
| Container | A two-stage Dockerfile that runs the tests while building |

## Run it

Needs Node 22 and npm.

```bash
npm ci
npm test
npm start   # then open http://localhost:8080
```

Set `PORT` to use another port.

## Technical details

- **API:** `GET /api/samples` lists the plans. `POST /api/plan` takes a sample id and the knobs, and also `surgeSec`, the length of the ramp in the simulation (15 to 300 seconds, default 120). A body over 20,000 characters is refused.
- **Latency estimate:** 1.35 times the round trip to the closest region, plus 14 ms for the relay. The round trips are sample values.
- **Privacy:** there are no accounts and no database, and the server does not save what you send.
- **Tests:** they cover the Launch day gates, the Tight latency blocks, four of the Cost-cut blocks, region-loss sizing, the node count in the pool command, the spike simulation, and the parsed Kubernetes documents for one region.
- **Not included:** the files are never applied to a cluster. The drain script named in the preStop hook and the session module imported by the metrics file are not generated. Image names are placeholders. There is no cost estimate and no rate limit.
