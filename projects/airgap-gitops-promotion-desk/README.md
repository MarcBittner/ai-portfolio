# airgap-gitops-promotion-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

**Live:** https://airgap-gitops-promotion-desk-demo.tanglement.dev

![A release held at restricted production with six failing checks](docs/screenshot.png)

A platform team runs a satellite imagery service in two places: clusters with internet access, and customer sites that have none. A release can work in testing and still fail at the disconnected site, because testing quietly downloaded what the package forgot. This desk finds those gaps, compares the live cluster with Git, and only lets the same tested build move forward. All data is invented.

## Try it

1. The page opens on **Restricted production**: held, 6 checks fail. One missing image is started by an operator, not by the chart's own pods.
2. Click **Rebuild with fixes**. Three checks still fail: staging has not run the new build, the cluster was edited by hand, and there is no room to upgrade.
3. Open **Development** and click **Promote to Development**, then **Staging** and **Promote to Staging**.
4. Open **Restricted production**. Click **Write the live change into Git**, **Upgrade one pod at a time**, then **Promote to Restricted production**.
5. Open **Business continuity** and click **Promote to Business continuity**. Under **Check your own chart output**, paste your own manifests and `zarf.yaml` and click **Check package**.

## Why it is built this way

- **Images are read from the rendered output**, including `*_IMAGE` variables, since that is where operators hide the ones a package misses.
- **Connected clusters warn, disconnected ones block.** The same fault is harmless where there is internet, which is why it reaches the site unnoticed.
- **A fix makes a new build that starts again at Development.** What reaches production is exactly what was tested.
- **Drift is a choice.** Reverting a hand edit can undo a real fix, so the desk shows what each option costs.

## Technical details

- Go 1.22, standard library HTTP server, one dependency (`gopkg.in/yaml.v3`), a single static binary on a distroless non-root image.
- JSON API: `POST /api/view`, `/api/act`, `/api/check`, and `GET /health`. The server keeps no state; the browser holds it.
- Tests cover the four package faults, the full promotion path, skipped environments and bad input.
- Not included: talking to a real cluster or Argo CD, building the Zarf archive, sign-in. Drift and node capacity are fixed sample data.

```sh
docker build -t airgap-gitops-promotion-desk . && docker run -p 8080:8080 airgap-gitops-promotion-desk
```
