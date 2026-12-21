# k8s-release-pipeline-gate

A merge gate for the platform engineer who owns a Kubernetes release end to end. One release is three files: the GitLab CI pipeline, the Helm values, and the Terraform for the cluster and its neighbours (DigitalOcean for the cluster, AWS for storage, Cloudflare for DNS). The gate reads all three together and says whether it is safe to ship, line by line, and in what order the change should roll out. All sample data is fictional and nothing touches a real cloud.

**Live:** https://k8s-release-pipeline-gate-demo.tanglement.ai · nothing touches a real cloud. Open `/#bad` or `/#good` to load a sample directly.

## Try this (about three minutes)

1. Press **Load release with problems**. The gate runs at once and says BLOCK.
2. Read the findings. The pipeline pushes `:latest` to the container registry, applies Terraform with no saved plan and deploys to production with no manual step and no `--atomic`. The chart has one replica, no probes, no limits. The Terraform has unpinned providers, no remote state, a literal cluster token, SSH open to the world, a public bucket and a cluster that does not upgrade itself.
3. Look at **Release order**: every step is shown as held by the gate.
4. Press **Load reviewed release**. The same three files, fixed: no findings, gate PASS, the order is open.
5. Edit any box and press **Run the gate** to see one finding appear or clear.

## Why it is built this way

- A release fails across file boundaries: the pipeline deploys the chart, the chart assumes the cluster. One gate over all three catches what three separate linters would each miss.
- Each finding names the line, why it hurts in production, and the fix, so the reader can steer a change without trusting a tool blindly.
- The order at the end is the one a careful engineer follows: plan, apply the reviewed plan, push a tagged image, render and diff, staging with automatic rollback, then production behind a manual approval.

## Technical details

- Python 3.11, FastAPI, one static page, no database. `src/relgate/checks.py` holds the rules (CI001 to CI007, HV001 to HV007, TF001 to TF007), `samples.py` the bad and reviewed releases.
- API: `GET /health`, `GET /api/samples`, `POST /api/review` with `ci`, `values`, `terraform` strings.
- Rules are text and block-structure checks. They do not run `terraform validate`, `helm template` or evaluate variables, and are a first gate, not a replacement for them.
- Tests: `pytest` in `tests/`, including a round trip that requires the reviewed release to pass with zero findings.
- Hosting: one small container listening on `$PORT`.
