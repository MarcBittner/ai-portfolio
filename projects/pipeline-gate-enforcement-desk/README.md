# Pipeline Gate Enforcement Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pipeline-gate-enforcement-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company says that every release is tested, scanned and approved. The steps are in every pipeline, but some of them turn
red and the release goes out anyway. This app reads the pipeline files, assumes that a gate fails, and shows a DevOps lead
where a bad release would still reach production, what to repair, and which gate can be made mandatory this week.

**Live demo: [pipeline-gate-enforcement-desk-demo.tanglement.dev](https://pipeline-gate-enforcement-desk-demo.tanglement.dev)**

The health insurer, its services and its pipelines are invented.

![Eight pipelines and four gates, with the point where a red scan is lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pipeline-gate-enforcement-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. All 32 gates are there on paper, and only 13 would stop a bad release. In **claims-api**, `trivy` fails, `| tee trivy.txt` hides it, and production is deployed.
2. In the row **quote-engine**, click the **Vulnerability scan** cell. It is the same line, and it **Stops it**: GitLab runs scripts with pipefail, GitHub by default does not.
3. In the row **eligibility-feed**, click **Tests**, then **Write the change** and **Keep this change**. One line closes three gaps. The headline counts 16.
4. Under **Which gate can you require this week?**, set **Build engineer** to `2` and press **Plan the week**. The vulnerability scan becomes possible, and tests move out, because both need the same Jenkins hours. With `3`, both fit.
5. Under **The files behind it**, set **File** to `claims-api`, delete ` | tee trivy.txt` and press **Drill again**. The headline counts 17.

## What it does

| Part | What it does |
|---|---|
| Table | Each pipeline and gate: *Stops it*, *Lets it through*, *Skippable*, *Cannot be told* or *Not there* |
| Detail | Each way into production that was tried, and the step where the red result is lost, with its line |
| Write the change | A diff, drilled again before you see it. **Download the patch** gives a file for `git apply` |
| Week | For each gate: the advice, the reason, and which releases a rule would refuse today |
| Files | Edit the samples or `estate.yaml`, or add your own pipeline |

## Why it is built this way

- **It follows the failure, not the step name.** Tool, shell, job and stage each decide whether red stays red. `trivy` without `--exit-code` passes with findings. A condition on Azure drops the check for success.
- **The shell rules are checked against real bash.** The tests run 47 scripts in three shell modes and compare the exit codes.
- **The worst way in decides.** A hotfix branch, a manual run or a *skip the scan* switch is a run of its own. Two switches set together are not tried.
- **It does not guess at a condition.** One that the file does not answer gives *Cannot be told*. A script such as `./release.sh` is not opened, so a deployment hidden in it goes unnoticed.
- **A change must prove itself.** It is offered only if the gate then holds on each way in it tried, the gates that held still hold, and no way in is lost.

![A written change with its diff and the second drill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pipeline-gate-enforcement-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Pipeline files] --> R[github, azure, gitlab, jenkins: read and replay]
  E[estate.yaml] --> R
  R --> S[shell.py: exit codes]
  R --> C[catalog.py: gates and deployments]
  R --> V[verdict.py: fail each gate on each way in]
  V --> X[fixes.py: change and drill again]
  X --> P[plan.py: hours, people, gates]
  E --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Readers | PyYAML with line numbers, own readers for Jenkinsfiles, shell scripts and conditions |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests
pytest -q
python -m uvicorn gatedesk.main:app --port 8080
```

To make a pipeline check itself, run `python -m gatedesk <file> --protected production --require tests,approval`. It ends with 0 when
the gates hold, 1 when one does not, and 2 when the file cannot be read.

## Technical details

- **Privacy:** the server reads files in memory for one request and does not keep them. Nothing in them is run. Your work stays in the browser tab, also after a reload.
- **Approvals:** required reviewers are settings, not code. The app believes what `protected` in `estate.yaml` says.
- **Plan:** whole gates come first, chosen by the releases they guard. Each change goes to one person. The hours are estimates in `estate.yaml`. Old findings that an enforced scan will stop on are extra.
- **Not judged:** scan quality, pull request checks, branch protection, and whether the scanned image is the deployed one.
- **Your own pipeline:** until `estate.yaml` names it, it counts as 1 release a week, and the page says so.
- **Not read:** scripted Jenkinsfiles, Jenkins matrix stages, templates and shared libraries. Add unknown scan tools under `commands`, and an unknown deployment job under `production`.
- **Limits:** 20 files of 60,000 characters, and 8 seconds for each request.
- **Not included:** sign-in, dated exceptions to a gate, and pull requests to your repositories.
