# Cloud posture PR gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-posture-pr-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

One line in a cloud settings file can put recordings on the open internet. This app checks
a proposed change before it is merged, fails the risky ones, shows a fix, and keeps a log of
verdicts for auditors.

**Live demo: [cloud-posture-pr-gate.demo.tanglement.ai](https://cloud-posture-pr-gate.demo.tanglement.ai)**

The delivery-robot company, its pull requests and its access log are invented.

![A failed check with two findings and their fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-posture-pr-gate/docs/main.webp)

## Try it

1. Pull request #214 is already selected. Press **Run the gate**. The check fails: the bucket is public and the uploader role can do anything.
2. Read the diff under each finding. The role fix keeps the actions and resources in the access log.
3. Press **Ask the model for a fix** on a finding.
4. Press **Apply all fixes**, then **Run the gate** again. It passes.
5. Under **SOC 2 evidence** you see both runs counted against each control. Press **Try to tamper** to see a changed copy caught.

## What it does

| Part | What it does |
|---|---|
| Run the gate | Scans Terraform and Kubernetes files with seven rules and gives pass or fail |
| Apply all fixes | Writes rule fixes into the files on the page. Resources with the same type and name get one fix between them |
| Ask the model for a fix | Asks a model for a new block. An unchanged block is reported as no fix |
| SOC 2 evidence | A chain of verdicts by control, downloadable as JSON |
| Does the policy work? | Runs labelled cases, including changes that look risky but are fine |

## How the AI is kept honest

- **Rules decide the verdict.** A finding from any of the seven rules fails the change. The limit: the rules are narrow and read plain resource blocks, not modules or variables.
- **A model fix is re-scanned before it is called accepted.** It must clear that finding and bring no rule hit at a new resource name. The limit: comparison is by rule and name, so a wider policy, an extra block with the same name or a deleted namesake can pass.
- **A wide role with no access log goes to its owner.** It is left for a person to change. The limit: only one plain heredoc policy per resource is read properly, so wide rights written other ways can pass. The access log is a sample.
- **A changed evidence record is detected.** Each record is hashed with the one before. The limit: there is no secret key, and records cut off the end are not noticed.

![The evidence log after a failing and a passing run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-posture-pr-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Block reader]
  P --> R[Seven rules]
  R --> F[Fixes and verdict]
  A -->|if configured| M[Model gateway]
  M --> R
  A --> E[Evidence hash chain]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Parsing | PyYAML for Kubernetes, a brace-matching reader for `.tf` files |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| Tests | pytest and a set of labelled cases |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/cloud-posture-pr-gate
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m posturegate.evaluate
PYTHONPATH=src uvicorn posturegate.api:app --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to use a model. Without it the page says no model is configured.

## Technical details

- **Rules:** `S3-PUBLIC`, `GCS-PUBLIC`, `IAM-WIDE`, `NET-OPEN`, `LB-NO-WAF`, `DATA-PLAIN` and `K8S-PRIV`, tagged CC6.1, CC6.6, CC6.7 or CC6.8.
- **Fix side effects:** applying fixes rebuilds a Terraform file from its resource blocks, so text outside resources is lost. The firewall fix also narrows open web ports in the same resource. Some fixes refer to variables you must define.
- **Limits:** at most 8 files and 20,000 characters. A session holds 200 records and gets 16 model calls, counted in memory.
- **State:** the evidence log and the model call count are held in memory. Each is lost on restart, or once 300 newer sessions have used that same feature. A passing run is not a SOC 2 report.
- **Privacy:** no sign-in. The page makes a random session id, which also goes to the model gateway with the block being fixed, the finding and, for a wide role, its access log entries.
- **Not included:** a connection to a real repository or cloud account.
