# Kafka and EKS request desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://kafka-eks-onboarding-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

An engineering team asks a platform team for a Kafka topic and a Kubernetes namespace. This app
says what would break, whether the brokers and nodes can take it with a zone lost, what it costs
the team each month, and writes the pull request.

**Live demo: [kafka-eks-onboarding-desk.demo.tanglement.ai](https://kafka-eks-onboarding-desk.demo.tanglement.ai)**

All teams, loads, the platform and the prices are made up.

## Try it

1. Press **Take the guided tour**, or work down the page.
2. The first request is held. Press **Apply the fixes** and the rules run again.
3. Pick **Growth: clickstream**. Keeping a week of clicks would fill the disks.
4. Change **Keep messages (hours)**, press **Check the request** and watch the cost move.
5. Under **The pull request**, pick a file and copy it.

## What it writes

Terraform for the topic (Mongey Kafka provider resource) and an IAM policy document scoped to it,
a namespace with a quota, a disruption budget and an autoscaler, Prometheus alert rules, a GitHub
Actions workflow and an on-call note.

## Limits

- Capacity is arithmetic on average and peak rates. It does not measure a cluster.
- The files are generated text. Nothing is applied to any cloud account.
- The workflow expects a repository layout with one folder per team under `requests/`, and Argo CD for the Kubernetes files.

## Run it

```bash
pip install -e ".[dev]"
python -m topicdesk   # http://127.0.0.1:8080
pytest
```
