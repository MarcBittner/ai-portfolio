# Has the security fix reached the customer environment?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fix-reach-across-environments-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A security fix is merged. Weeks later, the customer system still runs the old software. This app helps a platform team see which services are still exposed in each environment, what stops the fix, and the ordered steps that get it there.

**Live demo: [fix-reach-across-environments-demo.tanglement.dev](https://fix-reach-across-environments-demo.tanglement.dev)**

All services, images and advisories are invented.

![Fourteen services across dev, demo and customer, with the reason each is still exposed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fix-reach-across-environments/docs/screenshot.png)

## Try it

1. Read the headline: 11 of 14 services in `customer` still run a vulnerable package. Click **graph-query**. Git names the fixed digest, but the pods run the old one, because nobody synced.
2. Press **Try the usual fix: rebuild all and promote**. It drops to 6 of 14. The rest have an old pin, a cached layer, no signature or a missing sync.
3. Press **Show the fix plan**. You get three pull requests with diffs, five builds (two with `--no-cache`), then promotions and one sync, in order.
4. Press **Apply the plan**. The headline reads 0 of 14 and each row says **Nothing open**.
5. Press **Reset sample data**, click **exporter**, then the **Promote to** button for `dev`. The gate refuses the unsigned image.

## What it does

| Part | What it does |
|---|---|
| Headline | Counts exposed services in the last environment, and those whose image nobody can identify |
| Service table | One row per service, one column per environment, and what is stopping the fix |
| Row detail | The evidence: Dockerfile line, base, newest build, what pods run and what git names, plus **Promote to** buttons that go through the gate |
| Fix plan | Shared base rebuilds, pull requests, builds, then promotions and syncs by digest |
| Your files | Edit, paste, upload, add or remove a file, then press **Check these files** |

Paste your own Trivy JSON report into `scan.json`, or the output of `kubectl get pods -o json` into `envs/customer/pods.json`, and the answers change.

## Why it is built this way

- **Exposure is read from the running pods, not from git.** The app takes each `imageID` in `pods.json` and looks its digest up in the registry records. One old pod left in a rollout keeps the service exposed. Limit: a digest without a record counts as *unproven*, and the pod list is as fresh as your last export.
- **Versions follow Debian ordering.** `debver.py` handles epochs, revisions and `~`, so `3.0.9` sorts before `3.0.15`. Limit: other package formats follow other rules.
- **A rebuild follows Docker's cache rule for install lines.** With the same base digest and the same line, the old layer is reused and the old package stays. The plan adds `--no-cache` only when that matters. Limit: it assumes the build cache still exists.
- **Only the final stage ships.** The parser follows the final stage and its parent stages, so a vulnerable build stage does not flag the service. Limit: packages brought in by `COPY --from` are not seen.
- **Promotion moves one digest.** An environment takes what the one before it runs. Unsigned images are refused, and so is a build that would bring back an advisory. Limit: it guards these files, not a real cluster.

![The fix plan with pull request diffs, builds and promotions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fix-reach-across-environments/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Dockerfiles, Helm values, pod lists,<br/>workflows, registry records, Trivy report] --> B[React page holds the files]
  B -->|files with every request| A[FastAPI]
  A --> W[Load and check] --> E[Diagnose, plan, gate]
  E -->|report, new files, steps| B
```

The server keeps no state. An action returns changed files to the page.

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, PyYAML |
| Front end | React 19, TypeScript, Vite |
| Data | Files held by the browser, no database |
| Tests | pytest and ruff, TypeScript type check |

## Run it

Needs Docker. Run this in the project folder, then open http://localhost:8080.

```bash
docker build -t fix-reach .
docker run --rm -p 8080:8080 fix-reach
```

## Technical details

- **Inputs:** `platform.yaml`, `scan.json` (Trivy layout), `apt-index.json`, `registry.json`, `values.yaml` and `pods.json` per environment, a Dockerfile per base and service, and each service's `build.yml`. `registry.json` is this app's own summary of pushed images: digest, base digest, packages, install lines and signature.
- **Privacy:** files are processed in memory and not stored. The page keeps a copy in session storage until the tab closes. Visitors do not share data.
- **Limits:** 200 files, 2,000,000 characters, 100 services, 600 image records, no YAML aliases.
- **Modelled, not run:** builds, promotions and syncs are worked out from the files, and a sync is assumed to succeed. No Docker daemon, registry or cluster is contacted. Only `apt` and `apt-get` lines change packages. Package dependencies, apk, language packages and `RUN` heredocs are not read. The cache rule ignores source file changes.
- **Signatures:** a new build counts as signed only when its workflow calls the shared workflow named in `platform.yaml`. No signature is verified cryptographically.
- **Tests:** `pytest` covers each reason a fix fails to arrive on a small hand-worked platform, the sample counts, the gate, broken input and concurrent requests.
- **Not included:** sign-in, a live cluster or registry connection, risk acceptance records.
