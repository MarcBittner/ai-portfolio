# Grid Engine to Slurm move desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://grid-to-slurm-move-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A lab that moves from Grid Engine to Slurm has to carry every researcher's job script across. A
word-for-word rewrite can go wrong quietly: `h_vmem` is counted per slot, so writing it as `--mem`
gives an 8-core job an eighth of its memory. This desk translates a `qsub` script, marks what needs
a person, suggests request sizes from past runs, and lists what would stop the run from repeating,
with an Apptainer definition to pin it.

The examples and run histories are made up. A script is read as text and never run.

## Try it

1. Press **Guided tour**, or pick an example and press **Move to Slurm**.
2. Press **Use measured sizes** and watch the script change.
3. Paste your own script, and past runs as `elapsed_min,max_rss_gb,cores_used,gpu_util_pct`.

## Limits

- Common `#$` options only; site-defined resources and queues need your cluster's names.
- Not tested against a live scheduler. Submit one job by hand first.
- Past runs are pasted in; nothing reads `qacct` or `sacct` for you.
- The reproducibility checks are text patterns: they miss what they do not name.

## Run it

    pip install -e ".[dev]"
    pytest
    uvicorn movedesk.main:app --port 8080
