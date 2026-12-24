# Installer for one service on three clouds

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multicloud-agent-platform-installer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A software team has to install its AI service in its customers' own cloud accounts. This app
turns a short client brief into setup files for EKS, GKE and AKS, then estimates the monthly
cost and the uptime before anyone deploys.

**Live demo: [multicloud-agent-platform-installer.demo.tanglement.ai](https://multicloud-agent-platform-installer.demo.tanglement.ai)**

The clients and briefs are invented. Prices are a fixed, approximate table. Files are generated, never applied to a cloud account.

![The findings for the first client brief, with a proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-agent-platform-installer/docs/main.webp)

## Try it

1. The first scenario is loaded with a client brief. Press **Read the brief**. A table shows each field it found and where the value came from.
2. Press **Build**. The **Findings** tab shows 4 problems: no image tag, no resource limits, no health path, and a bill over budget.
3. Open **3. Generated repo** and pick a file: infrastructure files per cloud, chart values per cloud, and an Argo CD file that syncs the chart from Git.
4. Open **4. Cost and uptime**. Three clouds cost $668.44 a month against a $600 budget. The proposed two cost $392.68.
5. Open **5. Handoff note** and press **Write the handoff note**. Then open **Eval** and press **Run eval**.

## Screens

| Screen | What it does |
|---|---|
| Brief and spec | Reads the brief into an editable service spec |
| Findings | Problems in the spec, the proposed fix, and checks on the generated files |
| Generated repo | The files, before and after the fix |
| Cost and uptime | Monthly line items per cloud and the modelled uptime |
| Handoff note | A short client note and a runbook |
| Eval | Scores the checks against stored answers |

## How the AI is kept honest

A model is optional. It can help read the brief and word the handoff note. Cost, uptime, findings and fixes are plain code.

- **The model only fills gaps in the brief.** It can add a few listed fields that the text rules missed. Limit: a wrong number from elsewhere in the brief can be accepted.
- **A model's note is checked against the computed facts.** Limit: "a million dollars" and "$.600" pass, as does a real number in the wrong place.
- **The fixed spec is checked again.** The spec checks run on the result, and after a fix the page lists what remains. Limit: an image tag has no automatic fix, and secrets are spotted by the variable's name, so DB_PWD is missed.
- **The cloud fix is priced and checked.** It picks the cheapest set of clouds that passes the uptime and budget checks. Limit: uptime is rounded before the check, so a set a hair under the target passes. It can also pick a cloud the spec did not list, and if no set passes, the clouds stay.
- **Uptime is a formula, not a measurement.** It uses a figure for each cluster, which depends on replica count and tier, and with more than one cloud a figure for DNS failover. Limit: it assumes clouds fail independently.

![Monthly cost and modelled uptime before and after the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-agent-platform-installer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Client brief] --> I[Text rules, optional model] --> S[Service spec]
  S --> C[Spec checks and fixes]
  S --> P[Cost and uptime]
  S --> R[File generator] --> K[File checks]
  C --> H[Handoff note: model or template]
  P --> H
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI, Uvicorn, Pydantic |
| Generated files | HCL for infrastructure, a Helm chart, an Argo CD ApplicationSet |
| File checks | python-hcl2 and PyYAML |
| Page | One static HTML file with inline script |
| Model | Optional, over HTTP to a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No keys and no cloud account.

```bash
cd projects/multicloud-agent-platform-installer
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m refenv.evaluate
uvicorn refenv.api:app --port 8042
```

Then open that port. The evaluation rewrites `eval-report.md`.

## Technical details

- **Privacy:** there is no database. With a gateway set, it can receive the brief, the computed facts and the visitor's address.
- **Input:** the spec is YAML. Unknown fields are refused, and a brief over 4,000 characters is refused.
- **File checks:** for example, they parse the infrastructure files, look for unpinned providers and untagged files, and compare the chart values across clouds. They are not a plan or a security review.
- **Data:** the eval uses six stored scenarios and five labelled briefs. It does not call a model.
- **Model errors:** a reply with null content causes a server error. A model value outside the spec's ranges can make reading the brief fail.
- **Not included:** running the infrastructure files, a cluster, or measured uptime.
