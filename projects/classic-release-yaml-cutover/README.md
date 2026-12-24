# Classic release to YAML, without losing the controls

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://classic-release-yaml-cutover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that moves an old Azure DevOps release to a pipeline file can lose its safety rules
without noticing. The new pipeline runs, but it may ship to production with nobody's approval.
This demo plays the same situations through the old release and the new file. It refuses the
cutover until both give the same result.

**Live demo: [classic-release-yaml-cutover-demo.tanglement.dev](https://classic-release-yaml-cutover-demo.tanglement.dev)**

The release, names and apps are invented. Nothing connects to Azure DevOps.

![A tasks-only conversion: production deploys without approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/classic-release-yaml-cutover/docs/screenshot.png)

## Try it

1. Press **1. Convert the tasks**. The banner reads "7 of 11 comparisons differ". In the first row, Prod waits for approval in the classic release and deploys in your YAML.
2. Press **4. Cut over**. It is refused, and the banner lists the seven differences.
3. Press **2. Add controls to the YAML**. The file now has the branch conditions, queue rules and secret scope, but 5 comparisons still differ. Approvals and gates belong to the environment, not the file.
4. Press **3. Set environment checks**, then **4. Cut over**. The banner reads "Cleared to cut over" and lists the steps to take in Azure DevOps.
5. In the **azure-pipelines.yml** box, change `environment: billing-prod` to `environment: billing-production` and press **Rehearse**. The new name has no checks, so Prod would deploy unapproved. **2. Add controls to the YAML** writes the file again.

![A mistyped environment name: the cutover is refused again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/classic-release-yaml-cutover/docs/detail.png)

## What it does

| Part | What it does |
|---|---|
| Classic release today | The stages with their approval, gate, branch filter, queue rule and variable groups |
| Rehearsal | Eleven comparisons, stage by stage, with the differences marked |
| azure-pipelines.yml | The generated file, open for your own edits |
| Environment checks in Azure DevOps | What has to be set on each environment, because the file does not hold it |

## Why it is built this way

- **It compares behaviour, not text.** The two formats differ too much for a text diff to help. Each is played through the same situations instead. The limit: a difference outside the eleven comparisons is not seen.
- **It reads the YAML in the box, not what the converter meant.** Your edits are judged by the same reader as the generated file. That reader knows a small part of the YAML schema.
- **A setting it does not know stops the cutover.** An unread `enabled: false` could switch a deployment off. The answer names the setting. This also refuses some files that would work.
- **The server decides the cutover.** It plays the comparisons again when you press the button. It takes the environment checks from the page, so a real cutover still needs them confirmed in Azure DevOps.

## Architecture

```mermaid
flowchart LR
  C[Classic release] --> V[convert.py] --> Y[YAML in the box]
  V --> E[Environment checks]
  C --> R[rehearse.py]
  Y --> R
  E --> R
  R --> D{Same result?}
  D -->|yes| G[Cutover steps]
  D -->|no| X[Refused, with the differences]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, PyYAML |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src python -m releasecutover   # http://localhost:8080
```

Or in a container:

```bash
docker build -t classic-release-yaml-cutover .
docker run -p 8080:8080 classic-release-yaml-cutover
```

## Technical details

- **Trigger:** the classic release starts when a build finishes. The YAML does the same with a pipeline resource and `trigger: none`. The build and the file are assumed to be in the same repository, because the branch conditions use `Build.SourceBranch`.
- **Artifact path:** `$(System.DefaultWorkingDirectory)` in a classic task becomes `$(Pipeline.Workspace)` in a deployment job.
- **What the reader accepts:** one deployment job per stage, `runOnce`, task steps, variable groups, and branch conditions of the form shown. Templates, scripts, matrix jobs, schedules and agent pools are refused.
- **Tests:** a tasks-only conversion, the file or the checks alone, a mistyped environment, a stage that ignores a failed one, a weaker approval, a wider trigger, and unknown or repeated settings.
- **Data:** there is no database. Your YAML and checks are sent with each request and are not stored.
- **Not included:** importing your own release, a connection to Azure DevOps, and comparing agent pools. The input is one trimmed release definition that writes task and variable group ids as names.
