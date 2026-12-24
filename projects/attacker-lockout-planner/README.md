# Attacker Lockout Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://attacker-lockout-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

In a cloud break-in, the order of the containment steps decides whether they work. Rotate a secret
too early and the attacker reads the new one. This app plays a plan step by step against an attacker
who reacts at once, and shows what still works after each step.

**Live demo: [attacker-lockout-planner-demo.tanglement.dev](https://attacker-lockout-planner-demo.tanglement.dev)**

The company, its accounts, its keys and the incident are invented.

![The verdict and the table of what the attacker holds after each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attacker-lockout-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The usual order (secrets first, then the key, then the server) ends with **The attacker is still in**: 13 of 13 ways in still work.
2. Press a square in the row `prod/github-bot`. The route shows how the attacker reads the new value.
3. Press **Propose a plan that locks out**. The headline turns to **Locked out at 14:28**, after 14 steps.
4. Press **↓** on step 3, **Deny everything to release-deployer**. It now comes one step later, and the attacker is back in: with that role still open, the trust just removed is put back.
5. Tick **Releases** under **Must stay up** and propose again. The page says why no plan can do that. Untick it, tick **Backups to Azure**, and the new plan waits 90 minutes for Azure tokens to run out.

## What it does

| Part | What it does |
|---|---|
| What the attacker holds after each step | AWS users, roles, servers and secrets, plus GitHub, Azure and GCP, with the route behind each square |
| The plan, in order | Move, remove or add steps, see what each breaks, and open its commands |
| Before it goes back to production | Seven checks on the state after the last step, met or open with the reason. Two of them stay open for a person: the rebuild and the new trail records |
| The exports behind it, or your own | Edit or paste an IAM export, CloudTrail records and an estate file |

## Why it is built this way

- **What was seen and what was possible are kept apart.** `follow` in `sim.py` traces the leaked key through CloudTrail, from session to session. The IAM policies then show what else was in reach. Limit: the routes are keys, role trusts, secrets, shells and GitHub sign-in. Other changing calls in the trail, and rights such as `iam:PutRolePolicy`, are named in a warning and not followed.
- **Ended access is not the same as a closed door.** A role session outlives the key that opened it, a security group change leaves an open shell connected, and a cloud token outlives its secret by 60 or 90 minutes. The model holds each of these apart, with a test.
- **The attacker takes things back.** A session that may create keys, edit trusts, remove a deny or start a server undoes your step at once. That is a deliberate worst case. Limit: it takes back what you closed and does not open new accounts.
- **The proposed plan has no spare cutting step.** The planner starts with the full list, drops the costliest steps first and keeps what is needed. A test removes each cutting step of the sample plan in turn, and the attacker gets back in. Limit: it is not proven to be the shortest plan.
- **In doubt, it assumes access.** A condition on an allow counts as met, a rule on the GitHub branch does not count as protection, and a policy missing from the export counts as full access, with a warning.

![The proposed plan closes the ways in one by one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attacker-lockout-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: exports and plan] --> A[FastAPI]
  A --> L[sim.py: load, follow the trail]
  L --> C[actions.py: steps and commands]
  C --> P[planner.py: propose]
  C --> R[sim.py: play each step]
  I[iam.py: policy decisions] --> R
  P --> B
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Simulation and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/attacker-lockout-planner
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn lockout.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no export. The browser stores them with the plan and sends them with each check. Take real names and keys out before you paste.
- **Nothing is run:** the page writes `aws`, `az` and `gcloud` commands for a person to read and run. Names from an export are quoted for the shell. Turning off a key also ends the session tokens made from it.
- **Time:** a step counts as 2 minutes. Real changes can take longer to reach each region, above all in Azure.
- **Limits:** 80 steps, 100 users, roles or secrets, 5000 trail records. A proposal stops after 8 seconds and says so. Permissions boundaries and organisation policies are not read.
- **Data:** the sample files are in `src/lockout/sample`. The IAM file is the AWS export format with a list of access keys added.
- **Not included:** a connection to a cloud account, the rebuild of a server, a benchmark scan, sign-in.
