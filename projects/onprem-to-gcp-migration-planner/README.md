# Data center to Google Cloud migration planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://onprem-to-gcp-migration-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company moving out of its own server room needs to know where each server goes, what has to
move together, and whether it is safe to switch over. This app builds that plan from a server
list, a traffic log and the owners' notes, and refuses a switch-over while its checks fail.

**Live demo: [onprem-to-gcp-migration-planner.demo.tanglement.ai](https://onprem-to-gcp-migration-planner.demo.tanglement.ai)**

The data is invented and switching over is simulated.

![The sample servers and where each one goes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/onprem-to-gcp-migration-planner/docs/main.webp)

## Try it

1. Press **1. Read an owner note with AI**. For the server edi-gateway it finds a partner allow-list and a manual Monday restart, and shows the words each came from.
2. Press **2. Try to cut over (blocked)**. Before any wave has moved, you see "Refused" with the reasons: a blocker is open and an earlier wave has not moved.
3. Press **3. Clear the blockers and cut over**. The first waiting wave has its blockers marked resolved, gets a restore rehearsal and switches over, then a short briefing appears. Press it again for the next wave.
4. Press **4. Terraform, pipeline, runbook**, then **cloudbuild.yaml** or **runbook.md**.
5. Press **5. Score the note reader** to score the keyword rules.

## What it does

| Part | What it does |
|---|---|
| The estate | Sample servers, destinations, reasons and flags |
| Unknown unknowns in the owner notes | Reads a server's note, or text you type, for migration risks |
| Waves and cutover gate | Groups servers into dated waves, with blockers, checks and a briefing |
| Audit log | Recent actions and gate refusals |
| Firewall | Marks old rules keep or drop against the traffic log |
| Generated from the plan | Terraform, a Cloud Build pipeline and a runbook to download |
| Eval of the offline note reader | Scores the keyword rules |

## How the AI is kept honest

- **The model does not remove a flag the keyword rules found.** Rule findings are worked out from the note again each time the plan is built, and model findings are added on top. Limit: a model flag can keep a server on premises, which takes that server's blockers out of the waves. The rules skip sentences with phrases such as "no longer", and miss many paraphrases.
- **A model finding needs a known risk name and a quote from the note.** The quote needs six characters or more and must appear in the note. Limit: this shows the words are there, not that the model understood them.
- **A briefing is checked for new numbers.** The model rewrites computed facts. A reply with digits that do not match theirs (commas ignored), with "do nothing", or with "step 1", gives way to the plain facts. Limit: numbers written as words, and real numbers used wrongly, pass.
- **Switching over is checked by code.** Before a wave moves, three checks run: blockers resolved, earlier waves moved, and a restore rehearsal for waves holding databases or files. Limit: moves and rehearsals are remembered by wave number, so if a model finding regroups the waves afterwards they can attach to other servers. "Mark resolved" and the rehearsal are button presses.
- **With no gateway set the page still works.** The keyword rules and the computed facts answer, and the source label says offline rules.

![A refused switch-over with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/onprem-to-gcp-migration-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Sample servers, traffic and old rules]
  A --> P[Planner: placement, waves, gate]
  P --> F[Infrastructure code, pipeline, runbook]
  A -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, pydantic, served by uvicorn |
| Page | One static HTML page with its own script |
| Data | A Python module of sample data; session state in memory |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/onprem-to-gcp-migration-planner
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve     # http://127.0.0.1:8031
```

## Technical details

- **Placement:** Linux web and API servers go to GKE Autopilot, Linux batch jobs to Cloud Run jobs, MySQL and Postgres to Cloud SQL, file servers to Filestore, the rest to Compute Engine. A database with custom code also goes to Compute Engine. A server tied to hardware or to multicast stays where it is.
- **Waves:** moving servers that exchange database or file traffic share a wave. A server that stays on premises still reaches its database over the VPN.
- **Privacy:** with a gateway set and "use the free model" ticked, note text or wave facts, and your network address, go to the gateway.
- **Limits:** state is in memory; past 300 sessions the least recently used is dropped. A note over 800 characters is refused.
- **Data:** the test notes were written alongside the patterns, so the score is not a benchmark.
- **Not included:** no discovery agent, no VPN resources in the Terraform, no internet load balancers, and no apply step in the pipeline file.
