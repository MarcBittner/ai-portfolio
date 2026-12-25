# DevOps manager desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://devops-manager-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A manager of an operations team has to keep systems running and keep people well. This app shows
who is being woken at night, which fixes are late, which services are not safe to run, and what to
ask in each one-to-one meeting.

**Live demo: [devops-manager-desk-demo.tanglement.dev](https://devops-manager-desk-demo.tanglement.dev)**

The people, services, incidents and costs are invented.

![On-call load and late actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devops-manager-desk/docs/main.webp)

## Try it

1. Press **Reset data**. The first card reads 7 of 9 night pages on one person, and a warning says Sam is primary again in weeks 1 and 3.
2. Under primary on-call, set week 1 to **Mei Tanaka** and week 3 to **Jordan Ellis**. The warning becomes **Rotation has no warnings**. Give the action **Alert on indexer queue age** an **Owner**, and the second card reads 0 with no owner.
3. Open **Services and readiness** and press **Run readiness review**. session-gateway shows 8 blockers and 3 warnings. Press the Assign to Sam button on a finding to make it a tracked action.
4. Press **Load a passing example**, then **Run readiness review** again. It reads **Ready for production**, and the third card drops from 3 to 2.
5. Open **Team and 1:1s**, press **Draft 1:1 notes with AI** (it can take a while), edit the text and press **Save to 1:1 log**.

## Screens

| Screen | What it does |
|---|---|
| On call and incidents | Night pages per person, the next four weeks of on-call, follow-up actions and incidents |
| Services and readiness | Delivery figures and monthly cost per service, and a review of its Kubernetes and Terraform files |
| Team and 1:1s | One engineer's record, growth goals, draft meeting notes and a saved log |

Four summary cards stay above the screens: night pages, overdue actions, services not ready and cloud spend.

## How the AI is kept honest

- **Code writes the record part of the notes.** Night pages, overdue actions, finished work and incidents led come from the data, and the model supplies questions. Limit: the manager can edit the text before saving, and the edits are not fact checked.
- **Model questions are checked as a set.** Up to three lines ending in a question mark are kept. They are dropped together if there are fewer than two, or they hold a listed judging word such as "lazy" or a run of digits that is nowhere in the record (1 is let through). Limit: numbers written as words, and judgments outside the list, pass.
- **The page says where the questions came from.** A source line says whether a model or the record produced the questions. Limit: a reply of an unexpected shape can fail the request.
- **The readiness review parses the files.** It parses the Kubernetes YAML and the Terraform and applies nothing. Limit: it has a fixed list of checks, and warnings alone still read "Ready for production".

![A readiness review with its blockers and fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devops-manager-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> D[(Invented data in memory)]
  A --> R[Readiness checks]
  A --> N[Note builder and question check]
  N -.record.-> G[Model gateway]
  G -.questions.-> N
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| Server | Python 3.11 or later, FastAPI, Uvicorn |
| File parsing | PyYAML for the manifest, python-hcl2 for the infrastructure file |
| Container | One Docker image |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or later and Node 22.

```bash
cd projects/devops-manager-desk
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
cd web && npm ci && npm test && npm run build && cd ..
.venv/bin/python -m opsdesk
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to use a model through a gateway that needs no key and no model name. Without it, the questions are built from the record.

## Technical details

- **Readiness, manifest:** replicas, image tag, probes, resource requests and memory limit, secret-named variables with written values, running as root, and a PodDisruptionBudget.
- **Readiness, Terraform:** the checks include database zones, backups, deletion protection, storage encryption and a CloudWatch alarm.
- **Delivery figures:** deploy frequency, lead time, change failure rate and time to restore, computed from invented deploy records.
- **Night hours:** 10pm to 7am.
- **Privacy:** there is no login and visitors share one data set, so what you type can be seen by others. With a gateway set, drafting sends the invented engineer's record and the connecting address.
- **Storage:** held in memory and lost on restart.
- **Known fault:** some unusual YAML fails the review and breaks the shared data.
- **Not included:** connections to AWS, a cluster or a pager.
