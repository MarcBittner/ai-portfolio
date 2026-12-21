# incident-hunt-query-desk

![The guided hunt: five queries over one intrusion](docs/screenshot.png)

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

A response manager has to run a serious intrusion with people whose skills differ. This desk hunts one invented intrusion three ways (KQL, SQL and OSQuery), plans the forensic collection, and checks whether the responders on the roster hold the credentials each step needs.

**Live:** https://incident-hunt-query-desk-demo.tanglement.ai Every company, host, person and address is invented, and nothing touches a real system.

## Try this (about three minutes)

1. Open **Guided hunt** and press *Run the guided hunt*. Five questions run: an encoded PowerShell from a Word macro, an LSASS dump, a stolen service account logging on to a file server, two connections to a known command-and-control address, and the archive that left. Each shows the query, the rows and what they mean.
2. Open **Query console**. Run a KQL query, then rewrite the same question in SQL. The "Ran as" line shows the SQL a KQL query became. Try `DROP TABLE ThreatIntel` and read the refusal.
3. Open **Collection plan** and build a plan for `WKS-0142`: order of volatility, a PowerShell, a Velociraptor and a CyLR command, and a hashed manifest of the artifacts.
4. Open **Team coverage**. Each hunt step is tagged with the certification domain it exercises (GCIH, GCFA, GCFE, GCIA, CISSP). The roster has nobody with GCIA, so the network-log step shows as a gap.

## What it does not do

It is not a SIEM and runs no real detection engine. The data is a small synthetic set shaped like Sentinel, Defender and a Velociraptor collection. The KQL supported is a stated subset. Collection commands are generated text and are never sent anywhere.

## Technical details

- Python 3.11, FastAPI, in-memory SQLite. Tables are named like Microsoft Sentinel and Defender tables (`SecurityEvent`, `DeviceProcessEvents`, `DeviceNetworkEvents`) plus `ThreatIntel` and `CollectedArtifacts`. OSQuery mode exposes `processes`, `process_open_sockets` and `logon_sessions` as views.
- `kql.py` parses `where` (`== =~ != > < contains has startswith endswith in`, joined by `and`), `project`, `summarize count() by`, `sort by`, `take`, and compiles to parameterised SQL. Column names are checked against the table, values are bound, never concatenated.
- The SQL and OSQuery console accepts a single `SELECT` only, refuses comments and write or pragma keywords, caps rows at 200 and stops runaway queries with a progress handler.
- Artifact hashes are SHA-256 of the synthetic bytes; `/api/verify` recomputes and compares.
- Tests (`tests/test_core.py`): KQL translation and injection, read-only console, query budget, the guided story's row counts, the GCIA gap, hash verification.
- Run: `pip install -e .[dev] && pytest && uvicorn huntdesk.api:app`.
