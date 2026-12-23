# helm-chart-upgrade-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://helm-chart-upgrade-desk-demo.tanglement.dev

![upgrade desk with three blockers on a prod upgrade](docs/screenshot.png)

A platform team has to upgrade software it did not write: a message broker, a search cluster, a cache. The new package can quietly ignore a setting, shrink a disk, or be refused by the cluster halfway through. This desk finds those problems before anything is touched, then moves the upgrade through dev, staging and prod in order. The applications, settings and environments are invented.

## Try it

1. Click **3. prod**, then **Run preflight**. You see 3 blockers: the disk size and storage class would be ignored, so the disk setting would change.
2. Click **Move ignored keys**. The values file is rewritten and the blockers clear.
3. Click **Sync this environment**. It is refused with **Sync dev first: prod is promoted only after it.**
4. Click **1. dev**, then **Move ignored keys**, then **Sync this environment**. Do the same for **2. staging** and **3. prod**. A runbook and an ArgoCD Application appear.
5. Under **Application** pick **Log search (Elasticsearch)** and click **Run preflight**. Tick **Plan the orphan delete in the runbook**, then click **Sync this environment**.

## Why it is built this way

- Both chart versions are rendered with the real `helm template`, so the findings come from what the cluster would receive, not from release notes.
- What runs today is rendered from the committed values file and the upgrade from your edited one. Otherwise a renamed key would look unchanged.
- The server checks the dev, staging, prod order and re-runs every earlier environment on each sync. The disabled button is only a convenience.
- A risky step such as deleting a StatefulSet is never automatic. You plan it, and it is written into the runbook.

## Technical details

- Python 3.11, FastAPI (`/docs`), Helm 3.16 (checksum verified at build), a plain HTML and JavaScript page. One container, no database.
- Checks: values keys the new chart does not read, Kubernetes APIs removed by the chosen GKE version, immutable StatefulSet fields, changed container arguments, and app version jumps that need a stop in between.
- Tests: pytest renders the real charts and calls the API.
- Charts under `charts/` are small stand-ins written for this demo.
- Not included: a live cluster or ArgoCD (sync is simulated), Terraform, sign-in, your own chart upload.

```sh
docker build -t helm-chart-upgrade-desk . && docker run -p 8080:8080 helm-chart-upgrade-desk
```
