# Cloud Image Publish Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-image-publish-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that ships Linux images to public clouds has two daily worries: a bad image reaching a
region, and new machines installing from a stale package mirror. This desk tests one image build
in each cloud region, publishes what passed, and raises an alert when a mirror falls behind.

**Live demo: [cloud-image-publish-desk-demo.tanglement.dev](https://cloud-image-publish-desk-demo.tanglement.dev)**

The clouds and mirrors are simulated, and the data is invented.

![Test results by region above the archive mirrors](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-image-publish-desk/docs/main.webp)

## Try it

1. Press **Reset**, then **Run tests**. You see 17 passed and 1 failed. The failed target, azure/westeurope/arm64, is listed first with its cloud-init error.
2. Press **Promote**. It is refused. Press **Promote passing, hold failed**. 17 targets are published and 1 is held.
3. Press **Apply image fix**, then **Run tests**, then **Promote**. All 18 targets are published.
4. Under **Archive mirrors**, pick `aws/eu-west-1` and **stops syncing**, then press **Break mirror**. The mirror card shows a page alert and a runbook appears.
5. Press the four runbook buttons in order, from **1. Confirm with the mirror check** to **4. Verify and return traffic**. The alert clears. Press **Write post-mortem**.

The state is shared by everyone who has the page open. **Reset** starts over.

## What it does

| Part | What it does |
|---|---|
| Image publication | Runs four checks per target and has a button to publish the ones that passed |
| Archive mirrors | Shows each mirror's age, index hash, status and which mirror its clients use |
| Runbook | Walks an incident through four ordered steps, then writes a post-mortem |
| Event log | Records test runs, publications and incident steps with simulated times |

## Why it is built this way

- **Promotion is refused while a target is untested or failed.** The server checks each target's state, and holding the failed ones is a separate button. The limit: the publish step does not test again, so a mirror that breaks after the test run does not stop it.
- **A mirror page alert needs two time windows.** The burn rate must be high over both 1 hour and 5 minutes. The limit: on screen, the publication alert gives both windows the current share of held targets.
- **The mirror check works on real mirror files.** It reads the `Release` date and compares the SHA256 of a package index. The limit: it does not check the signature on that file.

![An open incident with the runbook steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-image-publish-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> D[Simulated desk in memory]
  D --> C[Image checks]
  D --> M[Release file check]
  D --> S[SLOs and burn rates]
  S --> R[Alert rules file]
  CLI[mirrorcheck command] --> M
  CLI --> W[Real package mirror]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| State | In memory |
| Monitoring | A generated alert rules file and a `/metrics` page |
| Infrastructure | Terraform for the AWS mirror hosts |
| Tests | pytest |

## Run it

Needs Python 3.11+.

```bash
cd projects/cloud-image-publish-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m imagedesk.mirrorcheck http://deb.debian.org/debian sid   # checks a real mirror
uvicorn imagedesk.api:app --port 8080   # http://127.0.0.1:8080
```

## Technical details

- **Fleet:** nine mirrors in four clouds, each tested on two processor types, from [fleet.json](src/imagedesk/fleet.json).
- **Checks:** boot time, cloud-init status, kernel flavour and the mirror.
- **Terraform:** [main.tf](infra/main.tf) reads the same fleet file. The app does not need it.
- **Tests:** they cover the mirror check, blocked and held promotion, both mirror faults, runbook order, alert windows, the rules file and the API.
- **Privacy:** the app has no model and no sign-in.
- **Not included:** real cloud accounts, real image boots, signature checks and a database.

### Runbook: mirror freshness

1. Run the mirror check and note the age and the hash result.
2. Point the region's clients at a healthy mirror, same cloud first.
3. Resync the broken mirror.
4. Run the check again, then return the traffic.

### Runbook: publication

1. Read the failed check for the held target.
2. Fix the image and rebuild that target.
3. Run the tests again. Publish when they pass.
