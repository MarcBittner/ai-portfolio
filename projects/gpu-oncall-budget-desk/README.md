# GPU cluster on-call desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-oncall-budget.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A training job holds many GPU nodes, and some of them start failing. The on-call engineer has to decide
whether to wake someone, what broke, which fix is safe and whether there are enough spare nodes. This desk
reads the node events and answers those four questions.

**Live demo: [gpu-oncall-budget.demo.tanglement.ai](https://gpu-oncall-budget.demo.tanglement.ai)**

All clusters, nodes and events are invented. No command is run: every action is a dry run.

## Try it

Open the demo and take the guided tour, or pick an incident, or paste your own events, one per line:

```
-47 gpu-007 leaf-1 XID79
```

## What it does

- **Alerts:** an error budget on healthy node-minutes, with multiwindow burn-rate rules (page above 14.4x over
  1 h and 5 min, or 6x over 6 h and 30 min; ticket above 1x over 24 h and 2 h).
- **Cause:** fixed rules tell separate GPU faults, one flapping leaf switch and stalled shared storage apart.
- **Fix:** only the action that matches the cause is allowed. An old checkpoint is dealt with before a drain.
- **Capacity:** a Poisson estimate of the chance that more nodes are in repair than there are spares.
- **Postmortem:** a blameless draft with the timeline, to download.

## Limits

The log covers the last 24 hours. The failure rate (4% of nodes a month) and repair time (5 days) are
assumptions. The cause rules know only the signals listed on the page.

## Technical details

Python 3.11 standard library only, one stateless HTTP service and one page. The rules are in
`src/gpudesk/core.py`.

```
python -m gpudesk.app    # from src/, port 8080
pip install -e '.[dev]' && pytest
```
