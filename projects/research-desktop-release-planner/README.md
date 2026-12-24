# Research desktop release planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://research-desktop-release-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Analysts work inside remote desktops that run on a company's own servers and reach the
internet through a gateway in the cloud. A new release can cut them off in the middle of
their work. This app rehearses the release first, shows who would be affected, fits the
engineering work into six weeks and drafts the note for managers.

**Live demo: [research-desktop-release-planner.demo.tanglement.ai](https://research-desktop-release-planner.demo.tanglement.ai)**

The servers, customers, sessions and tasks are invented.

![Eight servers drained and patched through an overnight window](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-desktop-release-planner/docs/main.webp)

## Try it

1. On **Rollout window**, read the verdict `ready, with hosts carried over`. No running session is cut off, and `esx-03` waits because one of its sessions outlasts the window.
2. Set **Order of work** to `As the ticket was written` and press **Run rollout**. The verdict turns to `not safe to run`, and **What goes wrong** lists the sessions cut off and the version clash.
3. Set **Order of work** back to `Drain first, cloud before broker`, set **Hours** to `12` and press **Run rollout**. All 8 hosts are updated and the verdict is `ready`.
4. Open **Team plan**. The list **Slips to the next release** gives each task left out and why. Set **Share held for reliability** to `80%` and press **Fit the release**: more feature work slips.
5. Open **Stakeholder update** and press **Write the update**. A short note appears, with the facts it was written from below it.

## Screens

| Screen | What it does |
|---|---|
| Rollout window | Simulates the release host by host in 15 minute steps, with a run sheet |
| Team plan | Fits platform and software tasks into six weeks, with dependencies |
| Stakeholder update | Turns the two results into a note a non-engineer can read |

## Why it is built this way

- **The simulator decides the verdict.** It counts sessions cut off and new sessions turned away, and no model takes part. It is a model of an invented estate, so its counts are not a promise about a real one.
- **A draining server takes no new sessions and is patched when its last one ends.** This holds for the drain-first order. Sessions here end at a set time; real ones can be extended.
- **The cloud gateway is upgraded before the broker.** A gateway here accepts its own version and one older, so the other way round stops new sessions.
- **Model wording is checked before it is shown.** A rewrite with a number that is not in the facts is refused, as is one that hides an unsafe plan or comes from the small backup model. Numbers spelled as words and other wrong claims can pass.
- **It works without a model.** A fixed template writes the note, and the page says which wrote it.

![The same release in ticket order, with sessions cut off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-desktop-release-planner/docs/ticket.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Rollout simulator]
  A --> D[Capacity planner]
  S --> N[Note: facts and template]
  D --> N
  N -->|optional rewrite, then checked| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Page | One HTML file with plain JavaScript |
| AI | Optional rewrite through an OpenAI-compatible gateway |
| Tests | pytest, run over many settings of the simulator and planner |
| Packaging | Docker image, non-root user |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
./run.sh          # http://localhost:8080
```

To let a model reword the note, set `LLM_GATEWAY_URL` to an OpenAI-compatible service before `./run.sh`.

## Technical details

- **Estate:** 8 virtualisation hosts named like vSphere ESXi hosts, 12 desktops each. Sessions come from a fixed seed, so a setting gives the same result each time.
- **Safe order:** gateway at the start of the window, broker 30 minutes later, then hosts with the shortest wait first. A host is drained when the remaining hosts, less the spares you keep free, can hold current sessions and the next two hours of arrivals.
- **Ticket order:** broker first, gateway two hours later, hosts rebooted with sessions on them.
- **Planner:** each group holds the chosen share of its days for reliability and the rest for features, taken in list order. Days one kind leaves unused are shown, not moved.
- **Privacy:** the app stores nothing. When a model is set, only the facts listed on the page are sent to it.
- **Not included:** no connection to vSphere, a cloud account or an identity provider. It does not patch anything.
- **Limits:** one patch time of 45 minutes, no live migration of desktops and no broker restart delay.
