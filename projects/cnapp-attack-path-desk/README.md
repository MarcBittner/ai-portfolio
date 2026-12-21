# cnapp-attack-path-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

Cloud posture checks tell you what is misconfigured. This shows what an attacker can actually reach: it chains misconfigurations across two AWS accounts into paths from the internet to patient data, then ranks fixes by how many paths each one breaks.

**Live:** https://cnapp-attack-path-desk-demo.tanglement.ai. Synthetic inventory; `POST /api/scan` also accepts your own.

## Try this

1. Open the live demo and read the attack paths: a jump host with an open admin port and an admin role reaches two patient-data stores; a public bucket is exposed directly.
2. Apply the top-ranked fix in the table (the over-broad role). The paths through the jump host close and the score rises.
3. Open any finding to see the Terraform that fixes it and the CIS AWS Foundations control and CISSP domain it maps to.

## Why it is built this way

- Checks (CSPM): public buckets and databases, open admin ports, unencrypted storage, instance metadata without tokens, wildcard IAM, partial audit logging, root without MFA.
- Paths (CNAPP-style): internet exposure, an instance foothold, the role it runs as, and the data that role can reach. A path exists only if every link is real in the inventory.
- Fix order is measured, not guessed: each fix is applied to a copy of the inventory and the paths are recomputed.
- No model is involved; the findings and paths are deterministic and the crosswalk is data in the rules.

## Technical details

- FastAPI + a static page; no database, no secrets, runs offline.
- `rules.py` (checks, Terraform fixes, CIS and CISSP mapping), `paths.py` (path search, fix ranking, fix application), `inventory.py` (sample data), `api.py`.
- `pytest` covers each rule, path existence and absence, fix effect on paths and score, and malformed input.
