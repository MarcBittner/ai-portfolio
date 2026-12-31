# Slurm or Kubernetes job desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A platform that runs science workloads often has two worlds: a Slurm cluster and Kubernetes. This
desk takes one job, picks the cluster, estimates the wait and the monthly cost, checks it for
security, cost, deadline and developer experience, and writes the files to run it: an sbatch
script and ParallelCluster queue, or a Job or Deployment with its EKS node group in Terraform,
plus a Prometheus alert. Three short on-call runbooks go with it.

Jobs, prices and queues are made up.

## Try it

Press **Take the tour**, or **Place the job**.

## Run it

```bash
cd projects/two-cluster-job-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn jobdesk.api:app --port 8080
```

## Limits

The rules are fixed and readable in `src/jobdesk/domain.py`; no model is called. The generated
files are a starting point and have not been applied to a cluster from here.
