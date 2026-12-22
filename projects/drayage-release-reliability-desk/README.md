# drayage-release-reliability-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drayage-release-reliability-desk-demo.tanglement.dev

![A release that failed its canary and was rolled back, with the alert it raised](docs/screenshot.png)

A company that runs software for container trucking cannot afford a bad release: dispatchers book loads, drivers send status and terminals report which boxes are ready. This page shows whether each waiting release is safe to ship, how much room each service has left against its uptime target, and whether the platform could recover from losing a whole cloud region. All data is invented and the cluster is simulated.

## Try it

1. Press **Reset demo**. Click **R-481**, then **Run release checks**. The image scan blocks it for a critical finding that has a fix. **R-482** is blocked the same way for a password written into its manifest.
2. Click **R-483**, **Run release checks**, then **Deploy canary**. It passes the checks, fails on real traffic and rolls back. The load booking alert turns to **page** and incident **INC-1** opens.
3. Click **R-484** and **Run release checks**: the feature is frozen because that service has spent its error budget. Run the checks on **R-485**, a reliability fix, then **Deploy canary**. It ships and the burn rate falls.
4. Under **Incidents**, type a cause in **Cause and fix** and press **Close incident**.
5. Press **Run failover drill**: both targets are met. Set **Standby cluster** to *Scaled to zero (cheaper)* and **Database replica** to *Lagging*, run it again, and both are missed. **Audit evidence** now lists everything you did.

## Why it is built this way

- A spent error budget freezes features but not reliability fixes, so the freeze cannot block its own cure.
- The canary decides by fixed limits on error rate and latency. Nobody has to notice a graph at 2 a.m.
- The policy and secrets checks read the manifests Helm actually renders, not the values someone meant to set.
- Every decision writes its own audit record with a SOC 2 criterion, so evidence is not rebuilt by hand before an audit.

## Technical details

- Python 3.11, FastAPI (`/docs`), one static page, Prometheus text at `/metrics`. State is in memory, shared by visitors, and cleared by a restart.
- `src/drayrel/core.py` holds the release checks, canary verdict, burn rate and drill arithmetic.
- `deploy/` holds what a real platform would run: a Helm chart and one values file per release, Terraform for image repositories, secrets and a cross-region database replica, an Argo CD application, a GitHub Actions release template with a Trivy scan, and Prometheus alert rules. `deploy/render.sh` renders the manifests the app reads. None of it is applied to a cloud account.
- Tests (pytest) cover each check, rollback and incident flow, drill targets, the API, and that the alert thresholds and committed manifests match their sources. The test that renders with Helm again is skipped where Helm is not installed.
- Not included: a real cluster or scanner (scan findings, traffic and drill timings are sample data), sign-in, stored history.

```sh
docker build -t drayage-release-reliability-desk . && docker run -p 8080:8080 drayage-release-reliability-desk
```
