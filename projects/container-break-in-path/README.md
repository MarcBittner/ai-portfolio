# Break-in path from one container

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://container-break-in-path-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone broke into one container of a web shop. A container is one running part of a program.
This app shows how far they can get towards the customer database, which line of the settings
allows each step, and the one change that stops them.

**Live demo: [container-break-in-path-demo.tanglement.dev](https://container-break-in-path-demo.tanglement.dev)**

The shop, its settings files and its cloud role are made up.

![The way from the public web pages to the customer database, step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/container-break-in-path/docs/screenshot.png)

## Try it

1. Leave **Which container was broken into?** on **storefront** and press **Show how far they get**. They reach the customer database in 6 steps, each with its file and line.
2. Press **Apply this change**. One line is added to `roles.yaml`. The way is shut, and 7 of 7 needed accesses still work.
3. Choose **report-mailer** and press the button. A different way leads to the database backups through the cloud role, in 4 steps.
4. Press **Apply this change** again, then **Reset sample data** to bring the first files back.

**image-resizer** reaches nothing. **orders-api** reaches the database because that is its job, so no line is offered.

## What it does

| Part | What it does |
|---|---|
| The way | Each step in plain words, the line that allows it, and a public page that describes the step |
| The change | The one line to add, edit or remove, tried on a copy before it is offered |
| The shop's own work | Seven things the shop must still be able to do, checked after every change |
| Other changes tried | Whether each rejected change left the way open or broke the shop |

## Who runs it this way

The steps are the ones the platform makers name in public:

- [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) lists listing secrets and workload creation as ways to gain more rights. RBAC is the Kubernetes rule system for who may do what.
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#serviceaccount-token-secrets) describes long-lived account tokens.
- [AWS: assign IAM roles to Kubernetes service accounts](https://docs.aws.amazon.com/eks/latest/userguide/associate-service-account-role.html) shows the trust rule, including the form that accepts every account in a namespace.
- [Kubernetes network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) says which connections are allowed.

## Why it is built this way

- **The answer comes from the files.** The app reads the same YAML and JSON a cluster would, and keeps every line number. A setting it does not understand stops it with an error instead of being skipped.
- **Permissions are compared with Kubernetes itself.** Tests load the files into a real API server (1.36) and ask it, for each account, what it may do with secrets and workloads. Both before and after a change, the answers must match.
- **A change must keep the shop working.** Each candidate is applied to a copy. It is offered only if no way remains and all seven needed accesses pass.
- **Nothing is shared between visitors.** The server keeps no state. Each request carries the changes its visitor applied, and only changes the app itself offered are accepted.

![The one-line change applied and the way shut](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/container-break-in-path/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI: app.py]
  A --> E[engine.py: who reaches what]
  A --> F[fixes.py: one-line changes]
  F --> E
  E --> R[files.py: read with line numbers]
  R --> S[(shop/ YAML and JSON)]
  T[tests] -. same files .-> K[Kubernetes API server]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Files | PyYAML |
| Database | none |
| Model | none |
| Tests | pytest, a real `kube-apiserver` with `etcd`, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/container-break-in-path
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m breakin
```

Then open http://localhost:8080. The API server tests are skipped unless `KUBEBUILDER_ASSETS` points at
`kube-apiserver` and `etcd`. On Linux, `scripts/ci/run-project.sh container-break-in-path` from the
repository root downloads them and runs everything.

## Technical details

- **Privacy:** the server receives a container name and the names of applied changes. It stores nothing and keeps no request log.
- **Limits:** network rules are worked out from the files and no real network enforces them. The AWS side is not compared with AWS.
- **Not modelled:** escaping to the underlying machine, the machine's own cloud role (assumed blocked from containers), running commands in other containers, and impersonation.
- **Data:** all made up.
- **Tests:** the rule, the chosen and rejected changes, the refusals and the API server comparison.
- **Assumption:** an account that may read a secret by name can learn the name.
- **Left out:** a scanner for your own files, scores, long lists of findings and any attack commands.
- **Main choice:** a small engine for the few rules in these files. Not taken: a graph database, which adds a service and hides the reasoning.
- **At ten times the size:** permissions would need an index by account, and fewer changes would be tried.
- **People's data:** none is held. A real cluster's files would name internal systems and should stay inside the company.
