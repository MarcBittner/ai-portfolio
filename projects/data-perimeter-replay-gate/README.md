# Data Perimeter Replay Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-perimeter-replay-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Cloud teams that hold sensitive government data use one organization-wide rule, a service control
policy, to stop stolen keys from reading it. The same rule can quietly stop the nightly backup. This
app replays logged AWS calls through the rule before anyone attaches it, and shows what would break
and which theft paths stay open.

**Live demo: [data-perimeter-replay-gate-demo.tanglement.dev](https://data-perimeter-replay-gate-demo.tanglement.dev)**

All accounts, roles and log records are invented.

![A draft policy on hold, with the callers it would refuse and the theft cases it closes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-perimeter-replay-gate/docs/screenshot.png)

## Try it

1. Read the answer at the top: **No. Do not attach it to** Production yet. Six callers that work today would be refused. The nightly backup is first, and nobody is paged when it stops.
2. Press **Caseload reporting**. The table shows each test in the rule beside the call. Under **Exempt the whole role**, press **Use it anyway**. One theft path turns to **Open**. Press **Undo last change**.
3. Press **Apply the safe repairs**. **What was repaired** lists five edits. The five theft paths stay closed and one caller is left.
4. Press **svc-data-export**. Nobody owns this key. Press **Fill in an example**, then **Refuse on purpose**. The answer turns to **Yes**. Press **Download Terraform**.
5. Set **Log window** to the last 14 days. The answer is **No** again: the monthly restore test is not in that window.

## What it does

| Part | What it does |
|---|---|
| Works today, would be refused | Refused calls by caller, with the owner, how often it runs and who notices |
| Must not work | Theft cases, such as stolen keys used from the internet |
| Must keep working | Cases no log holds yet, such as break-glass access and a failover |
| Repairs | Edits to the policy, each tested on the log window and the listed cases |
| Changes to the draft | The difference between the first policy and the current one |
| Release | Terraform with a rollback switch, and a change record with its evidence |
| Bring your own | Your policy, plan JSON, CloudTrail file or organization map |

## Why it is built this way

- **It evaluates service control policies and no other policy type.** Every level from the root to the account must allow a call, and a deny at any level wins.
- **It tells a service acting for a caller from a service using its own role, if the organization map lists the role.** Athena reading for a user passes `aws:ViaAWSService`. A backup service using its own role does not.
- **A repair is tested in both directions, against this log and the listed cases only.** Letting Athena through fixes the report and lets stolen keys in. The safe repair puts the Athena start actions under the same rule. Wide exemptions are never applied automatically.
- **"Cannot tell" is an answer, and it blocks the yes.** CloudTrail leaves out some condition keys.
- **A signature covers one unowned caller and named actions.** It is a typed name, not a login. If the rule later refuses more, it lapses. A listed workload cannot be signed away.

![Three repairs for one caller, two of which reopen a theft path](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-perimeter-replay-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|policy, target, window| A[FastAPI]
  L[CloudTrail records] --> T[trail.py: request context]
  O[Organization map] --> T
  A --> R[replay.py: before and after]
  T --> R
  R --> P[policy.py: allow, deny or cannot tell]
  X[repairs.py: edit and test again] --> R
  A --> X
  R --> F[release.py: perimeter.tf and change record]
```

## Stack

| Layer | Choice |
|---|---|
| Engine and API | Python 3.11, FastAPI, Pydantic |
| Page | TypeScript, React 18, Vite |
| Files | Service control policy and CloudTrail JSON in, `perimeter.tf` out |
| Tests | pytest, python-hcl2, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
cd web && npm ci && npm run build && cd ..
python -m uvicorn perimeter.main:app --port 8080
```

Tests: `pytest -q`, and `vitest run` in `web`.

In a pipeline, `python -m perimeter` takes a policy or plan file with `--log`, `--org` and `--target`. It prints the change record and exits 0 for yes, 1 for hold, 2 for bad input.

## Technical details

- **Privacy:** the server keeps no visitor input. Policy and signatures stay in the browser until **Reset sample data**. An uploaded log or map is gone on reload.
- **Limits:** a log may hold 10,000 records or 6 MB. The policy quota is taken as 10,240 characters; check it for your partition.
- **Policy support:** string, ARN, Boolean, IP address and `Null` operators. Others are refused with a message.
- **What a yes means:** no problem in this log and these cases. A theft path nobody listed is not found. Of the services that hand data back, it knows Athena, the Redshift Data API and CloudFormation.
- **Not included:** identity, bucket, key and resource control policies, and permission boundaries. A service control policy cannot stop callers from outside the organization.
- **Data:** a fixed set of 1,401 records over 45 days.
- **Tests:** hand-worked cases for the rules, repairs, signatures and broken input.
