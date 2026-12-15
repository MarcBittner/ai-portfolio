# odeko-demo

Paved road for cafe-business services: describe a service, tested code writes the repo, and a simulated console shows it surviving the morning rush.

Independent portfolio demo built for Odeko; not affiliated with Odeko and not their product.

Live (after deploy): https://odeko-demo.demo.tanglement.ai. All data is synthetic and every run is simulated; no AWS account is used.

## Try this

About three minutes, no model call:

1. Describe tab: press **Generate repo** for the prefilled `order-sync` service (mobile-order events, Postgres, 99.9% availability).
2. Repo tab: open `k8s/hpa.yaml`, then **Open as PR diff**.
3. Pipeline tab: **Replay morning rush**. With the HPA at most 3 pods, the SLO burn rate is far above 1 and the console pages; prod shows Degraded.
4. Back on Describe: set HPA max to 10, generate again, replay. Burn stays under 1.
5. Run the restore drill, then tick the oversized snapshot and run it again: it fails the target.

## Why this fits Odeko

The role (Senior DevOps Engineer) is tooling that raises engineering productivity, plus AWS, Kubernetes, Terraform and GitOps infrastructure that is highly available and secure. This demo is that loop for an invented cafe-business platform with three kinds of service (mobile ordering, wholesale supply catalog, delivery-route worker):

- Self-service: a plain-English description becomes a reviewable repo (Dockerfile, k8s with an HPA, Argo CD app-of-apps, Terraform module call, GitHub Actions deploy, `slo.yaml`).
- Reliability is checked, not asserted: the morning rush replays a synthetic opening peak against the generated HPA and SLO, so a bad scaling limit shows up as a page before it is deployed.
- Recovery is rehearsed: a restore drill times an RDS snapshot restore against a target.

Where AI is used: an optional model parser can read the free-text description into a spec (through the shared gateway when `LLM_GATEWAY_URL` is set). Its output is validated by the same normaliser as the rules parser, and tested template code writes every file. The guided path uses the "Rules engine (no model)" parser and makes no model call. Rush, plan, sync and drill numbers come from deterministic code, not a model.

## Technical details

- Stack: Python 3.11, FastAPI, Pydantic, PyYAML; the UI is one static HTML/JS file (no package.json).
- `generate.py`: pure templates, same spec gives the same bytes. 12 files per service.
- `rush.py`: reads `maxReplicas` from the generated `k8s/hpa.yaml` and objective, peak and per-pod capacity from `slo.yaml`, so regenerating with a new HPA changes the result. Load: 180 one-minute steps, a bell peak and a 3-minute spike; pods follow load at 70% target utilisation with a 2-minute readiness lag.
- `slo.py`: error budget = 1 - objective; burn rate = observed error ratio / error budget. Page when burn is above 1.
- `restore.py`: restore minutes = 4 + snapshot GB / 10 GB per minute, against a 20 minute target.
- State: the browser holds the generated repo and sends it back; the server keeps nothing between requests.
- Simulated: stage durations, Terraform plan text (rendered from the template variables), Argo sync tiles, rush and restore drill. The Terraform, manifests and workflow are illustrative, written as an example, never applied.
- Ported from the portfolio's `baseplate` project (scaffolder, templates, SLO view), as a new directory so the existing baseplate demo is untouched. Added the Odeko presets, `plan_render`, the Argo tiles, the rush and the restore drill.
- Not claimed: production use of any of this at Odeko; a live AWS account; real traffic or cost numbers.

## Run and test

```bash
pip install -e ".[dev]"
uvicorn odeko_paved_road.api:app --port 8080
ruff check src tests && pytest -q
```

Contract (DEPLOY.md): `Dockerfile` (non-root, `$PORT`), `GET /health`, `oracle.conf`.
