# Release Portability Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-portability-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team has one release that runs in its own cloud. It must also install at customers on other clouds, in their
own data centres, and behind a wall with no internet. Each place breaks for several reasons at once. This app reads the
real Kubernetes files, tells the team lead which work opens the most contract value for the days they have, and
writes the install files for those sites.

**Live demo: [release-portability-planner-demo.tanglement.dev](https://release-portability-planner-demo.tanglement.dev)**

The product and its customers are invented.

![The plan for ten days, with every blocker at every site](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-portability-planner/docs/screenshot.png)

## Try it

1. Read the answer at the top. Seven items in 6.5 days open the release at 5 of 9 sites. Starting with the most common blockers takes longer and reaches 3.
2. Press **Open the decision**. The National Archive has no shared disk, so the export worker cannot start there. Press **Try a shortcut**. It clears the problem but loses the exports, so it is refused.
3. Press **Propose a patch**. It moves exports to the site's object store. The checks pass, and **Approve this patch** becomes active. Press it.
4. Press **Plan with these days** twice. At 12.5 days the bank opens, at 15.5 the archive.
5. Press **Download overlays**, or change a number under **Days** in the work table and watch the plan move. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Sites | Which site opens, and which blockers the plan clears or leaves |
| Show site | Each problem with its place in the file, its fix and what a person must still confirm there. **Show this site's overlay** prints the patches |
| Decision | A fix that changes what the software does: proposed, checked, approved by a person |
| Work | Each item with its days, the sites it blocks and the sites that open with it |
| Overlays for the sites that open | A zip with Kustomize overlays, Argo CD applications and a change record with the open points for each site |
| Use your own release and sites | Paste rendered manifests and your sites |

## How the AI is kept honest

- **A model may propose, only a person approves.** The server judges an approved patch again each time it plans or writes files. A patch that fails is left out, and the page says so.
- **Eight checks judge a patch, whoever wrote it.** It must clear the problem and cause no new one. It must keep stored data, security settings, images and replicas, and touch nothing else. The checks do not start the software.
- **Switches come from the release.** An annotation in the manifest says which setting can be turned off, and how. A patch that removes a setting without its switch is refused.
- **No model, no gap.** Without `LLM_GATEWAY_URL`, or when the model fails or its patch is refused, a fixed recipe answers. The page says which one wrote the patch.
- **Open means checked again.** A site counts as open when the same checks find nothing after its patches. The checks read files and start nothing. Where Kustomize is installed, a test builds the nine sample overlays with it and checks the result.

![A shortcut that would lose data is refused, with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-portability-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: release, sites, days, approvals] --> L[load.py: safe YAML]
  L --> C[checks.py: 13 kinds of blocker]
  C --> F[fixes.py: routine patches, check again]
  F --> P[plan.py: best set of work]
  P --> B
  B -->|Propose a patch| A[ai.py: model or recipe] --> G[guard.py: eight checks] --> B
  P --> O[overlays.py: Kustomize and Argo CD files]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python, FastAPI, Pydantic, PyYAML, httpx |
| Front end | HTML, CSS and JavaScript modules, no build step |
| Output | Kustomize overlays, Argo CD applications, JSON change record |
| Tests | pytest, with the overlays built by Kustomize where it is installed |

## Run it

Needs Python 3.11 or newer. Then open port 8080.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
export LLM_GATEWAY_URL=...   # optional
.venv/bin/uvicorn portability.main:app --port 8080
```

## Technical details

- **Privacy:** nothing is stored on the server. The browser keeps your input until you reset. When a model is connected, **Propose a patch** sends it the resource and the site's profile.
- **The choice:** the planner compares the combinations of work that open whole sites, by contract value, then number of sites, then days.
- **Limits:** 200 resources, 40 sites, 300 KB for each text. YAML aliases are refused.
- **Model:** an OpenAI-compatible address, at most 300 calls a day (`AI_DAY_CAP`). `LLM_MODEL` and `LLM_API_KEY` are optional.
- **Not checked:** settings in a ConfigMap, host ports and rarer pod security rules, databases, network speed and the upgrade of data already at a site. Days are estimates by the reader.
- **To fill in:** the Git address and namespace of the Argo CD applications.
- **Not included:** sign-in, so the change record holds the approved patch but no name; a connection to a cluster, and a check that a site's profile is true.
