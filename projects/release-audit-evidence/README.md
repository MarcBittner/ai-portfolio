# Release Gate and Audit Evidence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-audit-evidence-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team that runs a health benefits platform has to ship often and still show an auditor that each
change was safe. This app blocks a release with risky cloud settings or urgent unpatched software,
and writes down the proof while the checks run.

**Live demo: [release-audit-evidence-demo.tanglement.dev](https://release-audit-evidence-demo.tanglement.dev)**

All services, people and findings are invented.

![A blocked release with five findings, each with its SOC 2 and HIPAA reference](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-audit-evidence/docs/main.webp)

## Try it

1. Press **Reset sample data**. On **Releases**, `claims-api` is selected. Press **Run security gate**. It is blocked with five findings, each with its SOC 2 and HIPAA reference.
2. Press **Apply suggested Terraform fix**, then **Run security gate** again. One finding is left: a critical vulnerability.
3. Open **Vulnerabilities** and press **Patch** on `CVE-SAMPLE-1042`. Back on **Releases**, run the gate again. It passes.
4. Type the author's name, as shown in the table, into **Approver name** and press **Approve and release**. It is refused. Type a different name and the release goes out.
5. Open **Audit evidence** and press **Verify records**. It counts the records and says none are altered. **Download audit pack** saves them as a JSON file.

## Screens

| Screen | What it does |
|---|---|
| Releases | Three changes waiting to ship, the gate, its findings, the fix and the approval |
| Vulnerabilities | Open findings with a deadline, and buttons to patch one or accept its risk |
| Audit evidence | Eight controls with their status, and the records behind them |

## Why it is built this way

- **Evidence is written by the check itself.** One gate run adds six records, one per control it checks, pass or fail. Patches, accepted risks and approvals add their own. Limit: pressing the Terraform fix adds no record, and a restart or reset clears the list.
- **An edited record shows up.** Each record carries a SHA-256 hash of its content and the hash of the one before it. The check names the first record that does not match. Limit: deleting the newest records, or recalculating each hash after the edit, is not noticed.
- **An accepted risk runs out.** It needs a written reason and an end date at most 30 days away. After that date the finding blocks again, if it is critical or overdue. Limit: a gate that has already passed is not run again when the date goes by.
- **The author's name is refused as approver.** Capital letters and outer spaces make no difference. Limit: there is no sign-in, so the app compares typed names. A second space inside the name gets past it.
- **The gate reads the plan, not the source files.** It checks the output of `terraform show -json`, which lists what will be created. Limit: it knows seven resource types. It misses rules open to the internet over IPv6, and rules written inside a security group.

![The audit evidence screen with controls and the chain of records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-audit-evidence/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] -->|JSON| A[FastAPI app]
  A --> G[gate.py: plan and vulnerability checks]
  P[Command in a pipeline] --> G
  G --> C[controls.py: SOC 2 and HIPAA references]
  A --> L[ledger.py: hash chain of records]
  A --> M[Memory: releases and findings]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Records | Hash chain in memory, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/release-audit-evidence
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn release_evidence.app:app --port 8080
```

## Technical details

- **In a pipeline:** `python -m release_evidence.gate plan.json vulns.json` prints each finding with its references and exits 1 when there is one.
- **What the gate checks:** database encryption, public access and backups; storage buckets that can be made public; ports open to the internet; broad access policies; secrets in plain text; and how long logs are kept.
- **Patch deadlines:** 7 days for critical, 30 for high, 90 for medium and 180 for low. An open critical finding blocks from the first day, the others once they are overdue.
- **Privacy:** there is no sign-in. Data is held in memory and shared by everyone who has the page open.
- **Tests:** the sample problems, the clean plans, the end of an accepted risk, the whole path from blocked to released, an edited record, and the command's exit code.
- **Limits:** the SOC 2 and HIPAA references are a starting map, not an audit opinion.
- **Not included:** imports from a real scanner, a real deployment, and saved history. No language model is called.
