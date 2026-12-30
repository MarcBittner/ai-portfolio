# AI for DevOps lab bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-devops-lab-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A hands-on lab is only useful if its automatic checks fail a wrong answer. This bench holds a
six-minute lesson on letting an AI agent work on infrastructure, two labs for it, and a test of
the labs themselves.

**Live demo: [ai-devops-lab-bench.demo.tanglement.ai](https://ai-devops-lab-bench.demo.tanglement.ai)**

The service, commands and passwords are invented. No command is run and no model is called.

![First-draft checks letting wrong answers through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-devops-lab-bench/docs/main.webp)

## Try it

1. Press **Take the 1-minute tour**, or go through the three tabs yourself.
2. **Lesson:** edit the script and press **Time the script**.
3. **Lab:** write allow, ask and block rules for the commands an agent proposes, or fix the Kubernetes manifest it wrote.
4. **Test the lab:** run the first-draft checks, then the tightened ones, and compare which wrong answers get through.

## How the checks work

- **Command rules.** Patterns are matched against the whole command, first match wins, no match asks a person. The tightened checks add a secret read through kubectl, `terraform destroy` and chained commands. The limit: these are text patterns, not a shell parser, and a real agent needs permissions in the cluster and cloud as well.
- **Manifest.** The first draft searches the text. The tightened version parses the YAML and checks every container. The limit: it reads one Deployment and does not apply it.
- **Lesson timing.** Words divided by 140 a minute.

## Run it

```bash
cd projects/ai-devops-lab-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn labbench.api:app   # http://localhost:8000
```
