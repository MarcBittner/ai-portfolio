# Release console: checks a new version before it goes live

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team that runs automated workflows for its customers must not ship a new version that changes
their results. This app replays saved runs on the new version, checks how much error room is left,
and then allows or blocks the release.

The releases, runs, customers and numbers are invented, and nothing is deployed anywhere.

![The pipeline screen with the list of releases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redbird-demo/docs/main.webp)

## Try it

1. Start it as in Run it and open the page. Pick release r-103 in the list. You see its six pipeline stages and a Terraform plan with 2 to add, 2 to change and 1 to destroy.
2. Open the **Determinism and SLO gate** tab and press **Replay 20 runs**: 16 of 20 match. Press **Promote** for r-103. It is blocked at the step named average.
3. Pick r-105 and press **Replay 20 runs**: all 20 match. Press **Promote**: it is blocked because the error budget is used up.
4. Pick r-104 and press **Promote**. It becomes the live release.
5. Open the **Targets** tab to compare the checklist for the three deploy targets.

## Screens

| Screen | What it does |
|---|---|
| Pipeline | Releases, stage times, the Terraform plan and the workflow and Terraform files |
| Determinism and SLO gate | Replays saved runs and shows the error budget |
| Targets | A pass or fail checklist for cloud, private network and on-premises setups |

## Why it is built this way

- **A release whose replayed output differs from the live one is blocked.** Each step's output gets a hash, and the first step that differs is named. Limit: only the 20 saved runs are compared, so a change they do not touch passes.
- **A spent error budget blocks a release even when the replay matches.** A 95th percentile step time over 800 ms blocks it too. Limit: these figures are fixed sample data.
- **A plan that deletes a database instance, file system or storage bucket is blocked.** Limit: it matches `db_instance`, `efs_file_system` or `s3_bucket.` in the resource address, so look-alikes are blocked and other data stores pass. No sample release triggers it.
- **The target checklist is read from the Terraform variable files.** It checks encryption, roles, backups, owner and alerts. Limit: it reads the files, not a running system.

![The blocked release with the run results compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redbird-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One HTML page] --> A[FastAPI]
  A --> S[Visitor session]
  S --> R[Replay engine]
  S --> E[Error budget check]
  S --> T[Plan summary]
  A --> C[Checklist] --> V[(Terraform files)]
  T --> V
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Screen | One HTML page with plain script |
| Infrastructure shown | Terraform module, three variable files, a release workflow |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn redbird_demo.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **No model:** the gates and the checklist are ordinary code.
- **Terraform and the workflow:** shown on screen and never applied. The plan is a saved file, and the same plan is used for the candidate releases.
- **Error budget:** the target is 99.9 percent success over 30 days.
- **State:** kept in memory for each visitor's browser cookie, at most 200 sessions. **Reset demo** starts yours over.
- **Access:** there is no sign-in.
- **Tests:** they cover the replay, the gates, the plan summary, the checklist and the API.
- **Not included:** a real cluster, a real deploy or live metrics.
