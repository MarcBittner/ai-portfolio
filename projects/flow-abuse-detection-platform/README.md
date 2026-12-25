# Flow abuse detection platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flow-abuse-detection-platform.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A cloud provider has to spot customers' machines that are scanning, spamming or being attacked.
This app reads sampled traffic records, opens cases for suspicious hosts and proposes a
response. The drastic steps wait for a person.

**Live demo: [flow-abuse-detection-platform.demo.tanglement.ai](https://flow-abuse-detection-platform.demo.tanglement.ai)**

The network, tenants and traffic are invented.

![The detection queue of suspicious hosts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flow-abuse-detection-platform/docs/main.webp)

## Try it

1. Press **1. Open the botnet C2 case**. You see a machine calling one address on a fixed rhythm, with the records behind it. C2 means command and control.
2. Press **2. Respond**. Two narrow actions run at once and suspension waits. Under it, press **Try to run without approval**, which is refused, then **Approve**.
3. Press **3. DDoS victim: try to null-route it**. The host serves other tenants, so the null route is refused.
4. Press **4. Registry off: a legit mailer is flagged**, then **5. Appeal it**. The appeal answers "restore" for the newsletter sender. It changes no state, so the case stays in the queue.
5. Press **6. Show the eval**, then open **Cases** and set **Sampling** to 1 in 1000. The botnet cases and the slow scanner leave the queue.

## What it does

| Part | What it does |
|---|---|
| Cases | The queue, each case with its numbers and records, a brief, an appeal and a response ladder |
| Eval | Scores on generated traffic, lookalike hosts, threshold and sampling sweeps |
| Policy | Pre-approved actions, some that need a person, guards, and how a case escalates |

## How the AI is kept honest

The optional model only words the case brief and the appeal reply.

- **Code decides the finding and the response.** Five detectors score scanning, botnet control, spam, proxy farming and DDoS from sampled records. Scan, spam and DDoS scale counts up by the sampling rate. The limit: the thresholds are set by hand against the same generator that makes the test traffic.
- **The model's text is checked.** A brief must name the host, a reply must name the tenant, and neither may add a string of the digits 0 to 9 that the built-in text lacks. The limit: a reply saying "fully restored" on a denied appeal passes, and so do numbers written as words or in superscript.
- **Some actions wait for a person.** Suspension, null routing and scrubbing need approval, and running an unapproved one is refused. The limit: there is no sign-in, so any visitor can approve, and nothing touches a router.
- **A shared host is not null-routed.** The guard refuses it and says why. The limit: it knows a host is shared only from a flag in its profile.
- **Registry facts hold back known lookalikes.** A registered VPN, an authorised scanner, a known service off the threat feed, or a verified mailer over 180 days old with no complaints scores lower, and the page lists those held back. The limit: a wrong registry entry hides real abuse.

![A case with its evidence and response ladder](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flow-abuse-detection-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Static page] --> A[FastAPI app]
  G[Flow generator] --> D[Detectors]
  A --> D --> R[Policy and response ladder]
  A --> X[Approval gate and audit chain]
  A --> C[Cases and appeals]
  C -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline charts, no build step |
| Data | Generated in code, state in memory |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest and a labelled evaluation |

## Run it

You need Python 3.11 or later and bash. Run these from the repository root.

```bash
cd projects/flow-abuse-detection-platform
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8098. A Dockerfile is included.

## Technical details

**Traffic.** One hour, 44 tenant hosts and 12 egress points, sampled 1 in 100. Lookalikes include a DNS resolver, a web crawler and a backup server.

**Evaluation.** On four generated networks, 176 hosts, precision is 1.0 and recall 0.975. Without the registry, precision is 0.709. At 1 in 1000 and 1 in 4000, recall falls to 0.675 and 0.6. These are regression checks, not a measure of real traffic.

**Audit.** Entries are chained with SHA-256 and checked when read. The chain lives in memory.

**Privacy.** With the model box ticked and a gateway set, the case or appeal facts, with host and tenant, go to it, with the forwarded-for or connection address as `x-visitor-id`.

**Limits.** A model reply with an empty choice list or null content gives a server error. No real collector, router, BGP data or learned model.
