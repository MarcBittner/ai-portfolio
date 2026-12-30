# Can this access ticket be closed?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://govcloud-access-ticket-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A desk for second-tier platform support in a controlled AWS environment. It holds a grant until
its approvals are proven, shows which policy layer denies an AWS call, and puts scanner findings
in patch order.

**Live demo: [govcloud-access-ticket-desk.demo.tanglement.ai](https://govcloud-access-ticket-desk.demo.tanglement.ai)**

All tickets, people, accounts and findings are made up. Nothing is connected to AWS, GitLab,
Keycloak or any scanner.

## Try it

1. Press **Guided tour**.
2. On ticket **T-1041**, change "U.S. person attribute on the account". "Not checked" waits, "No" refuses, "Yes" still waits for the data owner.
3. Under **Why denied?**, press **Trace the call**. The service control policy denies it. Set the region and the ARN to `us-gov-west-1` and trace again: allowed.
4. Under **Findings**, add a line to the CSV and order the queue.

## Limits

- The gates are this demo's runbook, written for the example. A real desk would use the team's own.
- The permission trace reads Effect, Action, NotAction, Resource and string conditions on the requested region. Any other condition gives "cannot decide". Session policies and resource policies are not read.
- The due days for findings are an assumption of the demo.
- The facts are what the engineer says was checked. Nothing is looked up.

## Run it

```bash
pip install -e ".[dev]"
pytest
uvicorn ticketdesk.api:app --port 8080
```
