# Release Wait Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-wait-desk.demo.tanglement.ai)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A release is slow when its jobs wait for each other. This app reads a GitHub Actions workflow that builds a Docker image and
releases it to Kubernetes on AWS, times its job graph, rewrites it with the changes you tick, and checks that production still
waits for every test and scan.

**Live demo: [release-wait-desk.demo.tanglement.ai](https://release-wait-desk.demo.tanglement.ai)**

The sample pipeline and all timings are made up.

![The sample release before and after the changes](docs/screenshot.png)

## Try it

Press **Guided tour**, or tick changes one at a time. Then paste your own workflow and type your jobs' real times over the estimates.

## What it changes

| Change | What happens in the file |
|---|---|
| Run the checks side by side | A test or scan job stops waiting for another whose output it does not use; later jobs name it in `needs` |
| Split the tests into four parts | A shard matrix for `pytest` (with `pytest-split`), `jest` or `vitest run` |
| Keep build layers and packages | `docker/build-push-action` with the GitHub cache, `cache:` on setup-python and setup-node |
| Build once, deploy that image | Removes a second `docker build` of the same tag from the deploy job |
| No stored AWS key | `role-to-assume` with `id-token: write` in place of an access key |
| Wait for the pods, or go back | `kubectl rollout status`, and `rollout undo` on failure |
| No two releases at once | A `concurrency` group that does not cancel runs on main |

## Limits

- GitHub Actions only. No Jenkins, GitLab CI or CodePipeline files.
- Times are fixed estimates per kind of step, found by pattern, until you type a job's real time.
- It reads the file and runs nothing. Comments are not kept. The AWS role, its trust policy and test split timings are yours to set up.

## Run it

```
pip install -e '.[dev]' && python -m pytest && uvicorn waitdesk.main:app --app-dir src
```
