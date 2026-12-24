# Paved Road Desk for Cloud Services

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-paved-road-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that set up cloud services by hand end up with open databases, missing backups and
alerts nobody trusts. This app gives them one shared way: code checks each planned change,
a person approves it, and new services start from the same template.

**Live demo: [aws-paved-road-desk-demo.tanglement.ai](https://aws-paved-road-desk-demo.tanglement.ai)**

All plans, services and error rates are invented. The app does not touch a real cloud account.

![The plan audit with an unsafe database blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-paved-road-desk/docs/main.webp)

## Try it

1. The page opens on **1 · Terraform plan audit** with a clean plan. It says "ready", with 3 resources and no findings.
2. Type `assistant` in the approver field and press **Approve**. The answer is "not approved", because a named person has to approve. Type a first name instead and it is approved.
3. Press **Quick database for a demo (unencrypted, public, no backups)**. The plan turns to "blocked" with four findings, each with its reason. Approving it is now refused.
4. Open **2 · Pipeline and alerts** and press **Canary breaks production**. The run stops at the check after the trial release, and the last stage is skipped. Then compare **Bad deploy 50 minutes ago**, which pages someone, with **Three-minute blip**, which does not.
5. Open **3 · New service for developers** and press **Create**. The sample request becomes three files, and a note says that the admin access it asked for was not granted.

## Screens

| Screen | What it does |
|---|---|
| 1 · Terraform plan audit | Checks a planned change, shows each finding, takes the approval and keeps the audit trail |
| 2 · Pipeline and alerts | Plays a release through seven stages, and tests alert rules on 72 hours of made-up errors |
| 3 · New service for developers | Turns a written request into the settings, pipeline and alert files for a new service |

## Why it is built this way

- **A plan with a finding cannot be approved.** The server runs the checks again at the moment of approval, so an old "ready" on the screen does not help. The limit is the rule list: it looks for the exact address range `0.0.0.0/0`, so a slightly narrower range that is still open to half the internet passes.
- **An approval needs a name that does not look like an assistant.** An empty name is refused, and so is one containing a word such as `bot` or `assistant`. There is no sign-in, so a made-up name passes, and a real surname with "bot" in it is refused.
- **A failed stage stops the release.** The stages after it are marked "skipped". The four releases are scripted, so this shows the order of the checks and is not a real build server.
- **An alert needs a long and a short time window to agree.** A three-minute spike is over the limit in the short window only, so it stays quiet. A small leak over two days opens a ticket. The error series are made up, and the limits would need tuning on real traffic.
- **An edited audit entry breaks the chain.** Each entry carries a hash of the one before it. Dropping the newest entry is not noticed, and a restart empties the log.

![A canary release rolled back by itself, and a three-minute blip that pages nobody](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-paved-road-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Policy rules]
  A --> P[Release stages]
  A --> S[Alert windows]
  A --> N[New service template]
  P --> R
  A --> L[(Audit log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | In memory, no database |
| Checks | Rules written in Python, run over the JSON form of a change plan |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. No keys and no cloud account.

```bash
pip install -e '.[dev]'
uvicorn paveroad.api:app --port 8080
```

Open port 8080 on your machine. Run the tests with `pytest -q`.

## Technical details

- **Policy rules:** `src/paveroad/rules.py` looks for public storage, unencrypted or public databases, short backups, admin ports open to the internet, wildcard permissions, short log retention and missing tags.
- **Alert limits:** 14.4 times the allowed error rate over 60 and 5 minutes pages. So does 6 times over 360 and 30 minutes. A rate of 1 over 4320 and 360 minutes opens a ticket. The target is 0.999.
- **New services:** the request is read by keywords, with no language model. If it names no service, the first words of the request become the name.
- **Privacy:** there is no login. Visitors share one audit trail, so a name typed there is visible to others. It keeps 40 entries, shows 15 and is emptied when the app restarts.
- **Input limits:** a plan over 50,000 characters is refused.
- **Tests:** five of the six tests pass. The sixth fails: it expects a badly named service to be refused, but the app falls back to the first words of the request.
- **Not included:** real cloud access, a real build server, user accounts and lasting storage.
