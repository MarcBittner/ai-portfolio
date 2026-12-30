# Platform change review desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Product engineers want to ship an AI feature; the infrastructure change comes with it. This app
reads the Terraform plan and says whether it can merge, explains each problem and its tradeoff in
plain words, estimates the monthly cost before and after, and writes the pull request comment.

**Live demo: [platform-change-review-desk-demo.tanglement.dev](https://platform-change-review-desk-demo.tanglement.dev)**

The team, the sample plans and the prices are made up.

## Try it

Press **Guided tour**, or:

1. Choose **Ship a new AI assistant service**. It is blocked: an open port, a role that can do everything in S3, no alarm.
2. Press **Apply this fix** on one finding, or **Apply every suggested fix**, and read the new cost.
3. Paste the output of `terraform show -json plan.out` to check a plan of your own.

## What it checks

Data stores destroyed or replaced; deletion protection turned off; non-web ports open to the
internet; S3 public access allowed; wildcard IAM on every resource; unencrypted storage; a
single-zone database; a single copy of a service; a new service, function or database with no
alarm; logs kept for ever. These are fixed rules, not a model, and passing them does not prove
a change is safe.

## In a pipeline

`python -m platreview.cli plan.json` prints the comment and exits 1 when the change is blocked, 2
when the plan cannot be read. [`pipeline/plan-review.yml`](pipeline/plan-review.yml) is an example
GitHub Actions job.

## Run it

`./run.sh setup && ./run.sh serve`, tests with `./run.sh test`.
