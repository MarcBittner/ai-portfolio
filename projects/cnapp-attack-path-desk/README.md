# Attack paths from the internet to patient data

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cnapp-attack-path-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team gets long lists of misconfigured cloud settings and has to pick what to
fix first. This app chains those settings into paths from the internet to patient data,
and ranks fixes by how many paths each one breaks.

**Live demo: [cnapp-attack-path-desk-demo.tanglement.ai](https://cnapp-attack-path-desk-demo.tanglement.ai)**

The two cloud accounts and their contents are invented.

![The posture score and the attack paths for the sample accounts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cnapp-attack-path-desk/docs/main.webp)

## Try it

1. Read **Attack paths to sensitive data**. Three paths run through a jump host with an open admin port and an administrator role. A fourth reaches a public bucket directly.
2. In the table under **Fix order (by paths broken)**, press **Apply** on the top row, the role that grants everything. The score rises from 47 to 53 and one path is left.
3. Under **All findings**, open a finding. You see a suggested change, a CIS control and a CISSP domain.
4. Press **Reset** to bring the sample back.

## What it does

| Part | What it does |
|---|---|
| Posture score | 100 minus a weight for each finding, not below zero |
| Attack paths | Chains found from the internet to stores marked as patient data |
| Fix order | Findings sorted by the number of paths their fix breaks |
| All findings | Severity, control, domain and a suggested change |

The checks cover public buckets and databases, buckets and databases without encryption, admin ports 22 and 3389 open to the internet, instance metadata without tokens, roles that allow all actions on all resources, logging that skips regions, and a root user without MFA.

## Why it is built this way

- **A path needs each link to be listed in the inventory.** It takes an open port, a way in (a vulnerable package or an open admin port), the instance's role, and S3, RDS or `*` actions in that role that cover a patient store by name or by `*`. A directly public patient store is also a path. The limit: deny rules, network routes and account boundaries are not modelled.
- **Fix order is measured by recomputing.** Each fix is applied to a copy of the inventory and the paths are searched again. The limit: fixes are tried one at a time, and the order counts paths, not severity.
- **The findings come from fixed rules, with no model.** The same inventory gives the same answer. The limit: it reads the inventory it is given and does not call a cloud account.
- **Each finding carries a suggested change.** The limit: the snippets are starting points. The one for a root user without MFA is only a comment, and the role one has a placeholder bucket name.

![The paths left after the top fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cnapp-attack-path-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  S[Sample inventory] --> A
  A --> R[Rules and score]
  A --> P[Path search]
  R --> F[Apply each fix to a copy] --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Page | One static HTML file, no build step |
| Data | A sample inventory in Python, with no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn cnappdesk.api:app --port 8080
```

## Technical details

- **Your own inventory:** send `POST /api/scan` a body with an `inventory` object that holds `accounts` and `resources` lists. Without that key the sample is scanned. A resource missing the id, type or account key is refused, and other missing fields can make the request fail.
- **Open means** the exact range `0.0.0.0/0` with a single port number. IPv6 is not read.
- **Way in:** for each instance the path search looks at the first open rule it finds.
- **Sensitive data** means stores marked `phi`.
- **The role fix** replaces the role's permissions with read access to the sample's static bucket, which suits the sample only.
- **Privacy:** the sample holds no real data, and the app writes nothing to disk.
