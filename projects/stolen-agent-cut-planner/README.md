# Stolen Agent Cut Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stolen-agent-cut-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

AI agents read text that strangers write, so one of them may be hijacked one day. This app follows the real permission
files from the agent to the things that must never leak. It then tells a security lead which few changes fit in this
sprint, and checks them against the access log so that no job breaks unseen.

**Live demo: [stolen-agent-cut-planner-demo.tanglement.dev](https://stolen-agent-cut-planner-demo.tanglement.dev)**

The company, its roles and its log are invented.

![Two hijacked agents reach four crown jewels, and the first plan would stop a job](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stolen-agent-cut-planner/docs/screenshot.png)

## Try it

1. Read the answer at the top. Two agents can reach 4 of 4 crown jewels. Five changes in 8.5 days would close every way, but would stop the quarterly export.
2. Press **Use the whole log**. The export ran 70 days ago, and 30 days of log could not see it. Now nothing stops, but 10 days are too few and one jewel stays open.
3. Press **Plan with these days**. At 11.5 days every way is closed and nothing in the log stops.
4. Press **Show the changed files** to see each line that goes and comes. **Download the handover** gives one note for each owner, with the files.
5. Open **Stolen** and take an agent off, or change the days or the approvals. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Crown jewels | The shortest way from a stolen agent to each one, step by step, and the step the plan cuts |
| Changes this sprint | What to cut, what to put behind an approval, which job gets its own account, with owner, evidence and days |
| Who still works afterwards | Every use in the log, played against the changed files: works, needs approval or stops |
| Use your own files | Paste cloud roles, cluster files, an access log and a list of what matters |

## Why it is built this way

- **It follows more than the obvious steps.** An agent that may start pods can run as any account in that namespace. A readable secret can open another role. A role that may pass other roles to a new function can act as them. Each of these is a step here.
- **Fewer changes can protect more.** Cutting all 18 permissions in the sample to what was used takes 15.5 days and still leaves 3 of 4 jewels open, because a used permission can be the dangerous one. The plan moves the job that needs it instead.
- **The changed files have the last word.** Before a plan is shown, the app writes its changes into copies of the files, reads the permissions again and looks for a way through.
- **The log is played in full.** You may plan from 30 days of log, but the check uses every day there is. That is how the quarterly export comes to light.
- **Missing permissions are refused.** A managed policy without its text, a `NotAction` or a role that is named but not in the files would make the answer look too good. The app stops and says what to add.

![At 11.5 days each way is cut, with the step that goes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stolen-agent-cut-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files, stolen agents, days] --> L[load.py: read or refuse]
  L --> G[graph.py: who can become whom]
  G --> P[plan.py: cheapest set of cuts]
  P --> C[change.py: write the changes, play the log]
  C -->|still a way through| P
  C --> B
  C --> H[handover.py: notes for each owner, files, record]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python, FastAPI, Pydantic, PyYAML |
| Front end | HTML, CSS and JavaScript modules, no build step |
| Input | AWS IAM role export, Kubernetes manifests, CSV log, YAML inventory |
| Output | Changed files, the old files for the way back, notes, JSON record |
| Tests | pytest, with paths and costs worked out by hand |

## Run it

Needs Python 3.11 or newer. Then open port 8080.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn cutplan.main:app --port 8080
```

## Technical details

- **Privacy:** nothing is stored on the server. The browser keeps your input until you reset.
- **The choice:** the planner cuts the shortest open way, looks for the next one, and keeps the cheapest set. When the days are too few, it protects the set of jewels with the most weight. For very large files it stops searching early and says so.
- **Days:** fixed estimates. 1 to cut a permission, 0.5 if nobody used it, 2 more for an approval role, 3 more for each job that gets its own account.
- **Limits:** 150 roles, 300 cluster resources, 8000 log rows, 8 crown jewels.
- **Read as open:** a `Deny` or a `Condition` on a permission is not counted, so the real reach may be smaller. The page warns about each.
- **Not checked:** permissions on buckets and keys themselves, network rules, organisation-wide limits, secrets kept in the cluster, and holes in software. A closed way means closed in these files.
- **Not included:** sign-in and a connection to a cloud account. It changes nothing by itself.
