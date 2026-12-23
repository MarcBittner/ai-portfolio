# impact-level-chart-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://impact-level-chart-gate-demo.tanglement.dev

![release path for IL2, IL4 and IL5 with gate findings](docs/screenshot.png)

A DevOps engineer releases the same mapping platform to three DoD impact levels, and each level has stricter rules than the last. This tool renders the Helm chart for IL2, IL4 and IL5, shows what would block each one, and only lets a release move up after it runs on the level below. It also estimates what each level costs to run and checks the cost tags. All data, images and prices are invented.

## Try it

1. Press **Reset sample data**. Under **Proposed change** pick **Debug shortcut: privileged map server** and press **Render and check**. IL2, IL4 and IL5 turn red, with findings HARD-01 and HARD-02.
2. Pick **Hotfix image with a tag and no digest** and press **Render and check**. IL2 passes with a warning. IL4 and IL5 are blocked.
3. Pick **Map server 11.4.0 upgrade**, press **Render and check**, then **Promote to IL4**. It is refused. Press **Deploy to IL2**, **Promote to IL4** and **Promote to IL5**: each level now runs r2.
4. Press **Roll back IL5**. IL5 returns to the baseline and the pipeline log records it.
5. Under **Impact level** keep IL2 and press **Apply suggested sizing to IL2**. The monthly estimate falls and only IL2 changes. **Download workload spec (CSV)** gives the sheet for the infrastructure team.

## Why it is built this way

- The checks read the output of `helm template`, not the values files, so they judge what the cluster would actually receive.
- Each rule blocks or warns by level. IL2 stays quick to iterate on while IL4 and IL5 demand image digests, a read-only filesystem and two replicas.
- A higher level accepts only the exact release values running below it, so nothing reaches IL5 untested. Sizing is kept per level, because load differs per level.
- Secrets are only ever references: the chart renders ExternalSecret objects that point at the level's approved store.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one plain HTML page, Helm 3 running in the container.
- `charts/gis-platform` holds the chart: `values.yaml` plus one file per level. It renders workloads, ExternalSecrets, a release pipeline Role and a default-deny NetworkPolicy.
- `rules.py` has 16 checks named after common hardening themes. They are not a STIG scan and carry no STIG rule numbers.
- Tests run real `helm template` through the API: each change request, promotion order, rollback, per-level sizing and bad input. CI runs them.
- Release history is in memory, shared by visitors and cleared on restart.
- Not included: a real cluster, a real secret store, image scanning, sign-in or live cost data. Deploy and roll back only record the release.

```sh
docker build -t impact-level-chart-gate . && docker run -p 8080:8080 impact-level-chart-gate
```
