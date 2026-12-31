# Provider takeover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://provider-takeover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A team is taking its Azure and AWS services back from an outside provider. Removing the provider's access
can stop backups, lock a subscription or leave nobody able to release. This desk rehearses the removal,
shows what would stop, puts the fixes in order and writes the hand-over papers.

**Live demo: [provider-takeover-desk.demo.tanglement.ai](https://provider-takeover-desk.demo.tanglement.ai)**

The services, identities and IDs are invented. Nothing connects to Azure or AWS.

## Try it

1. Press **Remove the provider's access**: every tie to the provider shows what it breaks.
2. Tick **Restore last night's export** first: it does not count until the backup has moved.
3. Press **Tick every step**: nothing breaks.
4. Read the cutover plan, the Service Desk runbook and the Terraform import blocks.
5. Fill in an Azure or AWS example and press **Find outside access**, or paste a redacted export of your own.

## How it works

| Part | What it does |
| --- | --- |
| `src/takeover/estate.py` | The made-up services, their ties to the provider and the steps that replace them |
| `src/takeover/rehearse.py` | Counts a step only when the steps before it are done, then lists what still breaks |
| `src/takeover/exports.py` | Reads role assignments or IAM role trust policies and lists access from outside |
| `src/takeover/outputs.py` | Cutover plan, runbook and import blocks |

Limits: the three services are a sample, not a discovery tool. The export check reads role assignments and role
trust policies only, not IAM users, app registrations or resource policies.

## Run

```sh
pip install -e '.[dev]'
pytest
uvicorn takeover.api:app --port 8080
```
