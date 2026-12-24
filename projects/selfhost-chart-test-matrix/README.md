# Self-host Helm chart test matrix

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://selfhost-chart-test-matrix.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Helm](https://img.shields.io/badge/Helm-0F1689?logo=helm&logoColor=white)](https://helm.sh/)

A company sells a password vault that customers install on their own servers. Each customer's setup differs, so the company often learns of a problem only from a support ticket. This app renders the install package (a Helm chart) for six kinds of customer cluster and reports what would break on each.

**Live demo: [selfhost-chart-test-matrix.demo.tanglement.ai](https://selfhost-chart-test-matrix.demo.tanglement.ai)**

The chart, clusters and issues are invented. Nothing is deployed to a cluster.

![The test matrix showing which checks break on each kind of cluster](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfhost-chart-test-matrix/docs/main.webp)

## Try it

1. The page opens on the default values, and none of the six clusters install. Click a cell marked "breaks" to see which object fails and why.
2. Press **Apply suggested values and re-render**. All six install. Each gets a short values file, and chart changes still owed are listed.
3. Press **Test the pull request**. A contributed log shipper adds 7 new problems on 3 cluster types.
4. Press **Triage this issue**. You see the likely cause, a draft reply, and whether a model or keyword matching picked it.
5. Under **Try a customer's values file**, edit the text and press **Render and check**.

## What it does

| Part | What it does |
|---|---|
| Test the released chart | Nine checks across six clusters, before and after suggested values |
| Gate a community pull request | Compares the problems with and without the contributed template |
| Triage a community issue | Picks one found breakage for a sample report, or one you type (10 to 1,200 characters), and drafts a reply |
| Try a customer's values file | Renders your values for one cluster and lists the failures |

## How the AI is kept honest

- **The Apply button checks its fix with another render.** The app merges the suggested values, renders the chart and repeats the checks. A pass means these nine checks found nothing. Triage shows suggested values without that second render.
- **The checks are narrower than a cluster.** They follow invented profiles. For example, the memory check counts only requests written in Gi or Mi, so a request of 100G is not flagged.
- **Chart changes still owed are listed.** After Apply, notes from the first run appear under each cluster. Only some failures carry such a note, and the triage reply offers values without it.
- **The model picks from found failures.** It chooses among up to four candidates from the matrix. It can still pick the wrong one of the four.
- **Numbers in a reply are checked.** A reply is replaced by a template if it is empty, over 700 characters, or has a run of digits found in neither the issue nor each candidate's cluster name and reason. A figure pieced together from digits found there, such as 30.26, gets through, as do numbers spelled as words.

![A contributed pull request that renders cleanly and still breaks three cluster types](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfhost-chart-test-matrix/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: fix and compare]
  P[profiles.py] --> E
  E --> R[render.py]
  R --> H[helm template]
  E --> C[checks.py]
  A --> L[llm.py: triage]
  E --> L
  L -->|if configured| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Rendering | the `helm` command line, PyYAML for the output |
| Page | one static HTML file with inline script |
| Model | optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | none; renders are cached in memory |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later and `helm` 3 on the path. The page is then at http://127.0.0.1:8000.

```bash
cd projects/selfhost-chart-test-matrix
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
uvicorn chartmatrix.api:app --port 8000
```

## Technical details

- **Clusters:** Azure AKS, AWS EKS, GKE Autopilot, OpenShift, an air-gapped restricted cluster, and k3s on one ARM box.
- **Checks:** API versions, ingress class, TLS certificate, storage binding, pod security, image pulls, CPU type, resource requests and node memory.
- **Custom values:** up to 3,000 characters. YAML aliases, unknown top-level keys and a section that is not a mapping are refused. A misspelled key inside a section passes silently.
- **Privacy:** with a gateway set, triage sends the issue text, the candidate failures and the visitor's address to it.
- **Model failures:** an unreachable gateway or an error status gives the template. A response with null content makes the triage request fail.
- **Tests:** the pytest files cover the matrix, the second render, the pull request, refused values and the reply guards. Most of them need `helm`.
- **Not included:** live clusters, a CI job against throwaway clusters, posting replies.
