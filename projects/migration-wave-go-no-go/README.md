# Migration wave go/no-go

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://migration-wave-go-no-go-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A company moves its systems to Google Cloud in waves, and the head of security architecture must say which ones may switch over on Saturday.
Security exceptions are approved one at a time, so nobody sees when two of them together open customer data to the internet.
This app reads the Terraform export, finds those paths, and plans the fixes that fit the team's hours.

**Live demo: [migration-wave-go-no-go-demo.tanglement.dev](https://migration-wave-go-no-go-demo.tanglement.dev)**

The parcel carrier, its systems, costs and exceptions are invented.

![The wave as it stands, with the path that two exceptions open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/migration-wave-go-no-go/docs/screenshot.png)

## Try it

1. Read **The path nobody approved**. EX-104 and EX-117 are each valid, but together they lead from the internet to the address book. 3 of 9 workloads may go; 8 can, with 30 hours of work.
2. Under **What more hours would buy**, press **Add the hours**. One more Network hour a week brings in `edi-gateway`. Press **Reset sample data** to go back.
3. Press **Agree this plan and check the build**. In Wednesday's state the broad role is gone, but someone granted it on another account. The path is still open, so the address book is held as well.
4. Press **Agree the repair and check Friday**. All 7 agreed changes are now in the export, and 8 of 9 may go.
5. Press **Sign the decision** for a record of what goes, what waits and which risk is carried.

## What it does

| Part | What it does |
|---|---|
| Path view | Draws each path from the internet to data, and marks each step as designed, excepted or not approved |
| Workload table | Go or hold, now and with the plan. **Your call** can set a hold or a must go |
| Workload details | Checks each STRIDE condition of the approved design against the export |
| Work before cutover | The chosen fixes, with specialist, hours and Terraform change |
| Team hours and dates | Change the hours or the date, and the advice and its cost change |
| Exception register | Change an expiry date, or withdraw an exception |
| Use your own export | Paste or upload a plan or a state, and edit the register behind it |

## Why it is built this way

- **One path may use one exception.** The app links public entries, service accounts, roles and data stores. If a path needs two exceptions, it is blocked, even when both are valid.
- **An exception must hold on the day.** It must outlast the cutover, run for 90 days at most, and its promised control must be in the export.
- **Moving a problem is not fixing it.** Agreed work is compared with the state export. If the old setting is gone but the path remains, the change reads "path still open".
- **The plan is checked before it is shown.** The solver finds the most valuable workloads that fit each specialist's hours. The fixes are applied to a copy, and all rules run again.
- **You sign on what was built.** The server refuses to sign on a plan. It also refuses while a must-go workload is blocked.

![Wednesday's state: the change was made, and the path is still open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/migration-wave-go-no-go/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Terraform code in infra] -->|make_exports.py| E[Sample exports]
  B[Browser: register and agreed work] -->|export and register| A[FastAPI]
  E --> A
  A --> R[Rules and path graph]
  R --> S[Solver for hours and value]
  S -->|fixes applied to a copy| R
  S --> B
  A --> M[Signed decision]
```

## Stack

| Layer | Choice |
|---|---|
| Rules, graph and solver | Python 3.11, standard library |
| API | FastAPI and Pydantic |
| Screen | One page in plain JavaScript and CSS |
| Sample wave | Terraform with the Google provider |

## Run it

Needs Python 3.11.

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn wavegate.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. Each request carries the export and the register, so visitors cannot affect each other. A state can hold secrets, so remove them before you paste one.
- **Data:** `plan.json` is real `terraform show -json` output for the code in `infra/`. Nothing is deployed: the two state exports are plans of the same code with changes switched on, in the state layout.
- **Rules:** 20 checks cover Cloud Run, GKE, virtual machines, firewalls, IAM, keys, storage, databases, perimeters, logs and scan results. Each names its CIS Benchmark or NIST SP 800-53 control.
- **Paths:** a right to connect to a database counts as reaching it; database logins are not checked. A conditional grant counts as a full one. Unlabelled stores count as restricted.
- **Unreadable access:** a grant whose role, member or scope is unknown until apply holds its workload.
- **Limits:** 6 MB and 1,500 resources for each export. The solver is exact for up to 12 workloads that need work; above that it takes the costliest first and says so.
- **Tests:** estates worked out by hand, the solver against brute force, damaged exports, and the sample from plan to signature.
- **Not included:** sign-in, live cloud access, network peering, load balancers in front of virtual machines, Kubernetes workloads, and the contents of custom roles.
