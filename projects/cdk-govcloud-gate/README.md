# Will this CDK stack ship to AWS GovCloud?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cdk-govcloud-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![AWS CDK](https://img.shields.io/badge/AWS_CDK-232F3E)](https://github.com/aws/aws-cdk)

A team that runs its systems on AWS has to move them into GovCloud, the restricted part of AWS
used for government work. This demo reads the infrastructure template before anything is
deployed. It lists what would fail there, which security controls are not met, and what the
setup costs each month.

**Live demo: [cdk-govcloud-gate-demo.tanglement.dev](https://cdk-govcloud-gate-demo.tanglement.dev)**

The platform, its data and its prices are invented.

![The deploy gate blocked, with open findings for the sample stack](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cdk-govcloud-gate/docs/main.webp)

## Try it

1. Read the four tiles. **Deploy gate** says "Blocked", with 3 **GovCloud blockers** and 8 **Control gaps**. **Sample cost per month** is $874.
2. Next to **CloudFront is not offered inside GovCloud**, press **Apply fix**. The blocker count drops to 2.
3. Press **Apply all fixes**. The gate says "Passes", every listed control reads "met", and the cost tile falls to $832.
4. Press **Download evidence CSV**. You get one row per control, with its status and a fingerprint of the checked template.
5. Under **Check your own template**, press **Check template**. The box holds one unprotected storage bucket. The answer is "Blocked", with 3 findings.

## What it does

| Part | What it does |
|---|---|
| Open findings | Lists each problem with the reason, the CDK change that fixes it and the resources involved |
| NIST SP 800-171 controls checked | Shows eight security controls as met or not met |
| Cost by line | Adds up sample prices for the resources in the template |
| Check your own template | Runs the same rules on JSON that you paste |
| Reset stack | Goes back to the starting stack with its 13 findings |

## Why it is built this way

- **It judges the template, not the source code.** The rules read the CloudFormation JSON that CDK produces, so the language of the CDK app does not matter. A YAML template is refused.
- **The same template gets the same answer.** The rules are plain code with no model and no network call. They cover only the 13 listed problems, so a pass is not proof that a real deploy works.
- **An open blocker or control gap fails the build.** `python -m stackgate` exits 1 while one is open and 0 when both counts are zero. Cost findings are printed but do not fail it.
- **The fixes are checked against CDK.** The server combines one prepared template per fix. A test compares the result with what CDK itself produces for no fix, each single fix and the full set. Other combinations are not compared.
- **The evidence points at one exact template.** The CSV holds a SHA-256 of it, so a changed sample stack gives a different fingerprint. It covers the sample stack, not a template you paste.

![The gate passing after the fixes, with the controls met and the cost by line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cdk-govcloud-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[infra/telemetry_stack.py, AWS CDK] -->|synth.py, ahead of time| T[One JSON template per fix]
  T --> M[stack.py combines the chosen fixes]
  M --> R[rules.py: findings, controls, cost]
  P[Pasted template] --> R
  R --> A[FastAPI] --> B[Browser page]
  R --> G[Build step: exit 0 or 1]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Infrastructure code | AWS CDK for Python (`aws-cdk-lib`) |
| Screen | One HTML page with its script inside, no build step |
| Tests | pytest, with ruff as the linter |

## Run it

Needs Python 3.11 or newer. The page runs without Node. The test that runs CDK is skipped without it, and `infra/synth.py` stops. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m stackgate src/stackgate/templates/base.json   # lists the findings, exits 1
uvicorn stackgate.app:app --port 8080
```

Then open http://localhost:8080. To rebuild the templates after a change to the stack, run `python infra/synth.py`, which needs Node.

## Technical details

- **Sample stack:** a network with two NAT gateways, a PostgreSQL database, a storage bucket, access roles, a Kubernetes cluster, a load balancer and a CloudFront distribution.
- **Privacy:** a pasted template is checked in memory and not stored. There is no database, no sign-in and no AWS account behind the page.
- **Input limits:** a pasted template may be 300,000 characters long. Text that is not a JSON template with resources gets a clear refusal.
- **Rule limits:** the bucket rule looks for encryption settings and a public access block, but does not read the bucket policy. The access rule reads separate policies, not ones written inside a role.
- **Tests:** they cover each finding being raised and closed, the cost changes, the match with CDK, the CSV, bad uploads and the exit code.
- **Not included:** a real deploy, a full NIST SP 800-171 assessment, a complete list of GovCloud service limits, and live prices.
