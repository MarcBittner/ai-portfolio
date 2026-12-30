# CFD cluster growth desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cfd-cluster-growth-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A simulation cluster that runs well at 50 nodes can fail on the way to 250. This desk checks each
step for subnet addresses, cloud quota, parallel efficiency, checkpoint stalls and file counts,
searches for the cheapest set of changes, and writes a cluster config, alarm rules and a runbook.

All data is made up. It is a planning model, not a measurement, and storage prices are examples.

## Try it

1. Press **Guided tour**, or read the first STOP in the ladder.
2. Press **Find the cheapest fix**.
3. Copy the cluster config or the runbook.

## Limits

- One case shape at a time; a real queue mixes sizes.
- The halo exchange, spine oversubscription and storage queueing are simple formulas with fixed constants
  (`src/growthdesk/model.py`). Calibrate against one measured run.
- The config file is a sketch to edit, not tested against a cloud account.

## Run it

    pip install -e ".[dev]"
    pytest
    uvicorn growthdesk.main:app --port 8080
