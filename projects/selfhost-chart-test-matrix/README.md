# selfhost-chart-test-matrix

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

When customers install your password vault on their own Kubernetes, the first time you hear about their cluster is the support ticket. This renders a sample Helm chart with the real `helm template` for six kinds of customer cluster (AKS, EKS, GKE Autopilot, OpenShift, air-gapped, and a single ARM box running k3s) and reports what would break on each. It suggests a values file per cluster, then renders again to prove the file works. It also gates a community pull request and triages community issues.

**Live:** https://selfhost-chart-test-matrix.demo.tanglement.ai. The chart, clusters and issues are invented; nothing is deployed to a cluster.

## Try it in three minutes

1. The page opens on the default values: no cluster installs. Click any red cell to see which object breaks and why (an API that no longer exists, an ingress class nobody handles, a volume two replicas cannot share, an x86-only database image on ARM).
2. Press **Apply suggested values and re-render**. All six install. Each gets its own short values file, and workarounds that really need a chart change are listed as still owed.
3. Press **Test the pull request**. A contributed log shipper renders cleanly and still breaks several cluster types.
4. Press **Triage this issue**. A model picks which found breakage explains the report and drafts a reply with the fix.
5. Paste a values file of your own under **Try a customer's values file**.

## Why it is built this way

- A chart that renders is not a chart that installs. The checks run on the rendered manifests against what each cluster actually offers.
- A suggested fix counts only after a second render passes.
- A workaround is not a fix: where the template itself is wrong, the report says so.
- Code decides, the model narrates. The model can only pick from failures the matrix found, and a reply that states a number not in those facts is replaced by a template. With no model the demo still works and says which path answered.

## Run it

Needs Python 3.11+ and `helm` on the path.

```bash
cd projects/selfhost-chart-test-matrix
pip install -e ".[dev]"
uvicorn chartmatrix.api:app --port 8000      # open http://127.0.0.1:8000
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the model on.

## Technical details

| Part | File |
| --- | --- |
| Sample chart (web, API, identity, SQL database, migration job, ingress, autoscaler) | `src/chartmatrix/chart/` |
| The pull request under test | `src/chartmatrix/pr/` |
| Cluster profiles | `src/chartmatrix/profiles.py` |
| `helm template` runner | `src/chartmatrix/render.py` |
| Nine checks on the rendered manifests | `src/chartmatrix/checks.py` |
| Fix, re-render, pull request comparison | `src/chartmatrix/engine.py` |
| Issue triage and its guards | `src/chartmatrix/llm.py` |

Limits: the profiles model each platform's documented defaults and are not live clusters. A fuller version would run the same matrix as a CI job against real throwaway clusters (kind, plus one managed cluster per cloud) after the render checks pass.
