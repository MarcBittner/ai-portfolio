# Silent alert finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://silent-alert-finder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyYAML](https://img.shields.io/badge/PyYAML-config-CB171E?logo=yaml&logoColor=white)](https://pyyaml.org/)

A platform team runs dozens of Kubernetes clusters from shared settings. If one setting stops a
metric before it is stored, the alert on that metric never fires and the dashboard stays quiet.
This app finds those alerts, shows which setting caused each one and plans the fix.

**Live demo: [silent-alert-finder.demo.tanglement.ai](https://silent-alert-finder.demo.tanglement.ai)**

The 36 clusters and their settings are invented.

![Coverage of 36 clusters with one blind alert traced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/silent-alert-finder/docs/main.webp)

## Try it

1. The top of the page shows 83 alerts that cannot fire, on 28 clusters.
2. In the table, click the red square for aws-use1-prod-1 in the Cilium column. The panel shows the metric passing the scrape and stopping at the relabel filter, set by layer cloud.aws.
3. Press **Check change**. The page starts with layer env.prod and the pattern `kube_pod_.*`. It says the change is blocked and marks the new blind spots yellow. Press **Clear change**.
4. Under **Root causes and rollout**, find "18 blind: dropped by collector". Press its button five times: dev, staging, then prod in three regions. The count at the top drops to 65.
5. Press **Show Terraform for alert rules**. Below the alert rules is a set of guards that raise an alert when the metric tracked for an alert stops arriving.

## What it does

- **Coverage by cluster.** A table of each cluster against eight alerts, filtered by environment or cloud.
- **Where the metric stops.** The hops for one alert, with a generated collector configuration.
- **Check a change before it merges.** Tries an extra drop rule on a settings layer and marks the working alerts that it would newly blind, judged by their tracked metric.
- **Root causes and rollout.** One proposed fix for each layer and cause, with the order of Terraform stack runs.

## Why it is built this way

- **Each alert is traced by one metric, hop by hop.** Scrape job, relabel filter, sample limit, then Mimir tenant; the first failed hop is named. The limit: this is a model of the settings, and no real Prometheus or Mimir is queried. Two alerts also divide by a second metric, which is not traced.
- **Each setting remembers its layer.** Settings are merged global, cloud, environment, region, then cluster, so the fix edits the layer where the mistake is.
- **The cost filter stays in place.** The fix keeps the drop rule and exempts the tracked metrics. Prometheus patterns have no lookahead, so the generated configuration marks those series first and the drop rules skip them.
- **Guards are built from the list of clusters.** A guard built from a cluster's own metrics could not fire when those metrics go elsewhere. A cluster missing from the list gets no guard.

![A proposed change that would blind more alerts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/silent-alert-finder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[YAML settings and alert list] --> E[Trace engine]
  B[One static page] --> A[FastAPI app]
  A --> E
  E --> F[Fix proposals and run order]
  A --> R[Collector config and Terraform text]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Settings | YAML read with PyYAML |
| Page | One static HTML file |
| Infrastructure files | Terraform for Mimir rule groups and Spacelift stacks |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
uvicorn silentalerts.app:app
```

Then open http://127.0.0.1:8000.

## Technical details

- **Settings:** `config/layers.yaml` holds the layers and `config/alerts.yaml` the eight alerts.
- **Sample limit:** sample counts are fixed estimates, and for some jobs they grow with node count. A scrape over the limit fails as a whole, so every alert on that job goes blind on that cluster.
- **Terraform:** `terraform/alerts` holds the rule groups and guards. `terraform/stacks` declares one stack per cluster, with staging after dev and prod after staging. The app does not run or apply Terraform.
- **Data and privacy:** there is no sign-in and nothing is stored. Rollout progress lives in the browser tab.
- **Input limits:** a proposed pattern is at most 80 characters, and some patterns that could run slowly are refused.
- **Tests:** they cover examples of the seeded faults, the layer order, that applying the proposed fixes leaves nothing blind, the generated relabel rules, rollout order and input checks.
- **Not included:** a real Prometheus, Mimir or cloud account.
