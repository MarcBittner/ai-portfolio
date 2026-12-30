# Cloud cut review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-cut-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cloud bill has to come down without the service getting worse. This app takes the cuts a cost
agent proposes and checks each one against reliability rules before it counts: an agent may apply
it, an owner must approve it, or it is blocked. Two cuts that each pass alone are checked together.

**Live demo: [cloud-cut-review-desk.demo.tanglement.ai](https://cloud-cut-review-desk.demo.tanglement.ai)**

All services, prices and load figures are made up.

## Try it

Press **Guided tour**, or:

1. Under **3**, press **Add to plan** on the smaller API machines. The cut to fewer API copies turns blocked.
2. Add the spot runners, type a name and press **Approve**.
3. Under **1**, raise the traffic to plan for. Verdicts change, and an approval given on the old numbers stops counting.

## How it decides

- Blocked: peak load over the limit, fewer than two copies or two zones, spot machines under data, audit logs kept under 365 days.
- Owner must approve: under 25% of the error budget left, a change that cannot be taken back, or a saving above the agent's limit.
- Everything else an agent may apply. No model is involved in a verdict.

It keeps no data on the server: the plan and approvals live in the open page. The name typed for an
approval is not checked against a sign-in.

## Run it

`./run.sh setup && ./run.sh serve`
