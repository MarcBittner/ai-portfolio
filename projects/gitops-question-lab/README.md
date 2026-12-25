# GitOps Question Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gitops-question-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

People who help developers with Argo CD, a tool that deploys software from Git, get the same
questions again and again. A written answer is easy to get wrong. This lab turns five such
questions into examples you can run, and drafts a reply and a tutorial once yours works.

**Live demo: [gitops-question-lab-demo.tanglement.dev](https://gitops-question-lab-demo.tanglement.dev)**

The questions, people and notes are invented, and the cluster is simulated.

![A developer question and what the simulated cluster does with it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gitops-question-lab/docs/main.webp)

## Try it

1. Open the page. It shows "Every release scales us back to 2 pods", already run. The last line says the release undid the autoscaler.
2. At the end of **Application (edit me)**, add the block below under `spec`, then press **Run sync**. The status reads "Synced", yet the page still says "Not fixed yet" and the cluster has 2 replicas.

   ```yaml
     ignoreDifferences:
       - group: apps
         kind: Deployment
         jsonPointers:
           - /spec/replicas
   ```

3. Press **Show a fix**. The cluster keeps 5 replicas and the page says "Fixed".
4. Press **Write the tutorial** to get a page with the question, what goes wrong, why, and the YAML that just passed. **Draft the reply** gives the short forum answer.
5. Type a sentence under **What confused the developer here?**, press **Add note**, then **Build feedback report**. Topics with the most notes come first.

## What it does

| Part | What it does |
|---|---|
| Developer questions | Five questions about autoscaling, pruning, manual changes, first deploy and release order |
| What the cluster does | Sync and health status, a table of resources and the event list |
| Application and manifests | Two YAML editors, with a sample fix |
| Publish the answer | A reply and a tutorial, available after a passing run |
| Feedback for the product team | Collects notes and groups them by topic |

## Why it is built this way

- **A tutorial is written only after a passing run.** The server runs your YAML again and refuses otherwise. The run reads one Application document, the first. The reply is a stored text plus your manifests if you changed them, else your Application, and the browser receives that text before anyone passes.
- **A misspelled key in the first Application document is reported.** `selfheal` for `selfHeal` returns an error. Sync option values are not checked, and a valid field the lab does not model, such as finalizers, is rejected too.
- **The server does not store your YAML or notes.** It answers each request from what was sent. The notes live in the browser page, so a reload drops them.

![A passing fix with the drafted tutorial](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gitops-question-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page: editors and notes] -->|JSON| S[Go server]
  S --> L[Lab package: parse YAML, simulate sync, check goal]
  L --> R[Result, tutorial or digest]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library `net/http` |
| YAML | `gopkg.in/yaml.v3` |
| Page | One embedded HTML file with inline script |
| Container | Docker, on an Alpine base image |

## Run it

Needs Go 1.22 or later. No database is required.

```bash
go test ./...
go run ./cmd/server
```

Then open http://localhost:8080, or the port you set in `PORT`.

## Technical details

- **What the simulation covers:** PreSync hooks, sync waves, an order for five resource kinds, pruning, self-heal, `ignoreDifferences` with JSON pointers to map fields (not into lists), `RespectIgnoreDifferences` and `CreateNamespace`.
- **Input limits:** a request whose JSON is over 64 KB is refused, at most 20 non-empty manifest documents, and at most 100 notes in a report. A note is at most 400 bytes once extra spaces are collapsed. Only the first YAML document of the Application is read.
- **Privacy:** there is no sign-in, database or model. Notes are sent to the server when you build the report.
- **Tests:** each question fails as asked and passes with its fix, `ignoreDifferences` alone loses the replica count, and several bad inputs return errors.
- **Not included:** a real Kubernetes API or Argo CD server, jqPathExpressions, Helm and Kustomize.
