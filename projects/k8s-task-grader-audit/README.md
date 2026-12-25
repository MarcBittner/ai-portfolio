# Kubernetes Task Grader Audit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://k8s-task-grader-audit-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A Kubernetes task that trains or tests an AI is only as good as its grader. If the grader accepts a wrong
NetworkPolicy, the model learns the mistake. For people who audit such tasks, this app hands in right and wrong
solutions, runs the task's own `kubectl` checks on each, and shows what the author must correct.

**Live demo: [k8s-task-grader-audit-demo.tanglement.dev](https://k8s-task-grader-audit-demo.tanglement.dev)**

The tasks, their graders and their mistakes are invented.

![A network policy task that has to go back to its author](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/k8s-task-grader-audit/docs/screenshot.png)

## Try it

1. Read the red line. Under **What the author must correct**, point 1 says that the grader accepts a wrong solution.
2. Press the **See:** button below it. One extra dash in that solution opens the database to the whole namespace, and the four checks still pass.
3. Press **Use this change** on point 1. The new check catches that solution, and the audit runs again. Do the same with the other two points until the page says **Ready to use**.
4. Press **Take back the last change** to see a point return, or **Copy feedback for the author**.
5. Open **Hand in your own solution**, paste a manifest and press **Hand it in**. For a task of your own, open **Read or change the task** and press **Audit this task**.

## What it does

| Part | What it does |
|---|---|
| What the author must correct | Names each fault, shows a solution that proves it, and offers a change |
| Solutions handed in | Compares what a solution does with what the grader says |
| Hand in your own solution | Judges your manifest by the goals and by the grader |
| Read or change the task | Holds the task text, start state, reference solution, grader and goals |
| How far to trust this page | Shows the comparison with a real cluster and what is not modelled |

## Why it is built this way

- **Behaviour decides, not spelling.** The goals say who must reach what, which pods must be ready and what must stay as it was. A solution is right when it meets them, however it is written. The limit: the auditor writes the goals, and a goal nobody wrote down is not tested.
- **Both kinds of wrong grader count.** The app makes other spellings, half-done work and typical mistakes from the author's reference. The limit: it only finds faults that one of its solutions, or yours, brings to light.
- **A changed check has been run before it is offered.** It must judge the solutions that prove the fault correctly, or the page describes the fault without a change. The limit: the other solutions are judged again only after you press the button.
- **The model of the cluster was compared with a real one.** 43 solutions were applied to Kubernetes 1.31.4 and graded there with the same commands, and 449 of 449 verdicts were the same. The limit: nodes, volumes, access rights and custom resources are not modelled, and for a grader command it does not know the page gives no verdict.

![A wrong policy that the grader accepts, with the line that makes it wrong](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/k8s-task-grader-audit/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Page] -->|task and solutions| W[Web Worker]
  W --> G[Go checker as WebAssembly]
  G --> V[variants.go: right and wrong solutions]
  V --> C[cluster.go: pods, services, policies]
  C --> K[kubectl.go: the grader's checks]
  C --> O[goals.go: what was asked for]
  K --> A[audit.go: faults and tried changes]
  O --> A --> P
  F[FastAPI] -->|files only| P
  R[realcheck on a real cluster] -->|cluster-check.json| P
```

## Stack

| Layer | Choice |
|---|---|
| Checker | Go with the Kubernetes API types and the jsonpath library from client-go |
| In the browser | WebAssembly in a Web Worker, JavaScript, HTML and CSS |
| Server | Python 3.11, FastAPI |
| Tests | Go tests, pytest, and a comparison with k3s |

## Run it

Needs Go 1.23 or newer and Python 3.11.

```bash
sh build.sh
go test ./...
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn graderaudit.main:app --port 8080
```

## Technical details

- **Privacy:** the audit runs in the browser. The server hands out files and receives no task. Your work is kept in the browser until **Reset sample data**.
- **Grader commands:** `kubectl get` with `-o name` or `-o jsonpath`, `wait`, `rollout status`, and `exec` to open a connection. Each check expects a text, a part of a text or an exit code.
- **Objects:** Deployment, Pod, Service, ConfigMap, Secret, Namespace and NetworkPolicy.
- **What the cluster model works out:** default values, shortest spelling of amounts, endpoints, probes, memory kills, missing ConfigMaps, rolling updates that get stuck, name lookup and policies in both directions.
- **Programs in images:** a manifest does not say how much memory a program needs or where it listens. The author writes that under `facts`.
- **Limits:** 200,000 characters for each text, and 30 seconds for an audit. The first change loads about 5 MB.
- **Real cluster:** `go run ./cmd/realcheck` applies the solutions to the cluster in your `KUBECTL` and writes the record. Use an empty test cluster, because it deletes objects.
- **Not included:** a language model, sign-in, Helm charts, Jobs, StatefulSets.
