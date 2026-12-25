# Find what a chart upgrade would break, before it runs

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://helm-chart-upgrade-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team has to upgrade software it did not write: a message broker, a search
cluster, a cache. The new package can ignore a setting without a word, or be refused by the
cluster halfway through. This app looks for those problems first, then walks the upgrade
through dev, staging and prod.

**Live demo: [helm-chart-upgrade-desk.demo.tanglement.ai](https://helm-chart-upgrade-desk.demo.tanglement.ai)**

The charts, settings and environments are invented.

![A production upgrade with its blockers listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/helm-chart-upgrade-desk/docs/main.webp)

## Try it

1. Press the "3. prod" step, then **Run preflight**. There are 3 blockers: two disk settings would be ignored, and a field of the running set would change.
2. Press **Move ignored keys**. The values file is rewritten and the blockers clear.
3. Press **Sync this environment**. It is refused with "Sync dev first".
4. Press "1. dev", then **Move ignored keys**, then **Sync this environment**. Do the same for "2. staging" and "3. prod". A runbook and an Argo CD Application appear.
5. Under **Application** pick Log search (Elasticsearch), press **Run preflight**, tick **Plan the orphan delete in the runbook**, then press **Sync this environment**.

## What it does

| Part | What it does |
|---|---|
| Values file | The settings for one environment, which you can edit |
| Findings | Blockers, warnings and planned steps from the preflight |
| What Helm would change | Old and new objects side by side |
| Runbook | The steps to run, with the Argo CD Application |

## Why it is built this way

- **Both chart versions are rendered by Helm itself.** Findings about APIs, fields and arguments come from the rendered objects. The limit: the charts are small stand-ins written for this demo.
- **Today's state comes from the committed values file.** The old version is rendered from that file and the new one from your edited text, so a renamed key shows as a change. The limit: no cluster is read.
- **A sync checks the earlier environments again.** The server renders them and refuses if one has a blocker. The limit: which ones count as synced is what the page sends.
- **A risky step is planned by a person.** A change to a fixed field of a StatefulSet blocks until you tick the plan, which writes the delete into the runbook. The limit: the sync is simulated, so nothing is run.

![The page after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/helm-chart-upgrade-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: checks and runbook]
  E --> H[helm template]
  C[(Charts and values in charts/)] --> H
  C --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic, PyYAML |
| Rendering | Helm 3.16 |
| Page | Plain HTML, CSS and script files |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer on Linux (x86_64 or arm64); the helm script downloads a Linux program. Run these from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
sh get-helm.sh bin
export HELM_BIN=$PWD/bin/helm
pytest
uvicorn upgradedesk.app:app --port 8080
```

## Technical details

- **Ignored keys:** key names are joined with dots and looked up in the new chart's `values.yaml`, so a key typed with a dot in its name can slip past. The templates are not read for this.
- **Removed APIs:** three are known, for Ingress, PodDisruptionBudget and HorizontalPodAutoscaler.
- **Fixed fields:** `serviceName`, `selector`, `podManagementPolicy` and `volumeClaimTemplates` of a StatefulSet.
- **Arguments and versions:** the first container's arguments are compared, and two applications have a listed version to stop at on the way.
- **Input:** an environment being checked is refused if its values file is over 8000 bytes or holds `&` or `*`.
- **Privacy:** there is no sign-in, and the text you edit is sent to the server to be rendered.
- **Tests:** pytest renders the charts and calls the API.
- **Not included:** a live cluster or Argo CD, your own chart upload.
