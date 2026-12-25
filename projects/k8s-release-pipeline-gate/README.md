# Release gate for a Kubernetes rollout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://k8s-release-pipeline-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A release can look fine file by file and still break production. This app is for the engineer
who owns a rollout. It reads the pipeline file, the chart settings and the infrastructure code
together, and says whether to block the merge.

**Live demo: [k8s-release-pipeline-gate.demo.tanglement.ai](https://k8s-release-pipeline-gate.demo.tanglement.ai)**

The sample release is invented. Nothing touches a real cloud.

![A release with problems, blocked, with findings listed by file and line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/k8s-release-pipeline-gate/docs/main.webp)

## Try it

1. Press **1. Load release with problems**. The gate runs at once and shows BLOCK, 19 errors and 4 warnings.
2. Read the findings table. Each row gives the file, the line, the rule, the problem and a fix.
3. Scroll to the release order. Each step is marked as held by the gate.
4. Press **Load reviewed release**. The same three files, corrected, show PASS with no findings.
5. In the Helm box, change the replica count from 3 to 1 and press **2. Run the gate**. One warning appears and the gate still passes.

## What it does

| Part | What it does |
|---|---|
| `.gitlab-ci.yml`, `Helm values.yaml`, `Terraform` | Text boxes for the three files of one release; you can paste your own |
| Merge gate | Shows BLOCK when there is at least one error, else PASS; warnings do not block |
| Findings | Rows with file, line, rule, severity, problem and fix |
| Release order | A fixed list of rollout steps up to the production upgrade, held while there are errors; it starts with the infrastructure plan when the pipeline text mentions terraform |

The pipeline rules look for:

- an unquoted job image on one line with `:latest`, or with no colon at all
- a `docker push` line that says `:latest`
- a value of 16 or more characters on a name ending in token, password, secret or api_key
- a line with `terraform apply` and `-auto-approve` that does not mention `tfplan`
- a job with `helm upgrade` but no `--atomic`, or an upgrade job that mentions production and has no manual step
- upgrade jobs in a file with no `helm lint`, `template` or `diff`

The chart rules look at the image tag, resource requests and limits, both health probes, a replica
count set below two, a disruption budget, the root user and literal credentials. The Terraform rules
look at versions for the DigitalOcean, AWS and Cloudflare providers, remote state, literal
credentials, an SSH address list written on one line that is open to everyone, a `public-read`
AWS bucket, and a DigitalOcean cluster without auto upgrade or without any autoscaling setting.

## Why it is built this way

- **The three files are judged together.** One errors count decides the gate. The limit: the rules do not compare values across files, for example whether the chart tag matches the pushed image.
- **The rules are plain text checks.** The same input gives the same findings, with no model. The limit: they do not run Terraform or render the chart, and a probe name written only in a comment counts as present.
- **Each finding says where and how to fix it.** It carries a line number and a fix. The limit: a finding about something missing points at line 1, or at the section, job or command concerned.
- **The order is advice, not automation.** The app prints the steps and runs none of them. The limit: the list is fixed, and the two Terraform steps appear only when the pipeline text mentions Terraform.

![The corrected release passing with the release order open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/k8s-release-pipeline-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Pipeline file] --> C[Rule checks]
  V[Helm values] --> C
  T[Infrastructure code] --> C
  C --> G[Block or pass]
  C --> F[Findings by line]
  G --> O[Release order]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Rules | Text patterns and block matching, no model |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/k8s-release-pipeline-gate
pip install -e ".[dev]"
pytest
PYTHONPATH=src uvicorn relgate.api:app --port 8080
```

Open http://localhost:8080 in a browser. Adding #bad or #good to the address loads a sample on arrival.

## Technical details

- **Data:** both sample releases are text in `src/relgate/samples.py`.
- **Privacy:** the text you paste is sent to this app's server and checked there. The code writes it to no file or database.
- **Limits:** the server refuses more than 20000 characters from one box, and the page shows no message for that. The credential rule needs a value of 16 characters or more and skips lines that contain a `$` sign or `var.`.
- **Interface:** `GET /health`, `GET /api/samples` and `POST /api/review` with the fields `ci`, `values` and `terraform`.
- **Tests:** they check that the bad release hits its rules and the corrected release has no findings.
- **Not included:** sign-in, a connection to GitLab, and any call to a cluster or cloud.