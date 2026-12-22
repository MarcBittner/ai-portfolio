# aws-cutover-slo-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://aws-cutover-slo-gate-demo.tanglement.dev

![Migration board with a rolled back search service](docs/screenshot.png)

A healthcare platform is moving from its own servers to AWS, and the people using it must not notice. This demo moves each service a little at a time, measures the new side against the promises made about speed and uptime, and says whether to go on, wait or go back. When it says go back, it shows the slow or failed request and drafts the review of what happened. All services and traffic are invented.

## Try it

1. Open the page with **Clinical evidence search** selected. Press **Shift 5% to AWS and check 1 hour**. The banner reads ROLL BACK: AWS is spending the error budget 90 times too fast.
2. Look at **Distributed trace of one AWS request**. Twenty four amber database queries cross the link back to on-premises, one per search result.
3. Press **Post-incident review draft** to read the timeline, cause and corrective actions. Press **Prometheus alert rules** to read the rules behind the page.
4. Press **Roll back to on-premises**, then **Apply fix: Add an RDS read replica in AWS**. Press the shift button four times. Each step reads PROCEED and the service ends fully on AWS.
5. Click **Member report export** in the board and press the shift button. It reads HOLD: too few requests reached AWS to judge, so quiet traffic is not counted as a pass.

**Device safety alert feed** fails for a different reason, and **Supply price benchmark API** moves cleanly.

## Why it is built this way

- **Traffic is split by weight.** The old side stays warm, so going back is one number (`aws_weight = 0`), not a redeploy.
- **Burn rate, not raw error count.** A page needs both the 1 hour and the 5 minute windows over 14.4, which catches a real fault quickly and ignores a spike that has already ended.
- **Latency is an objective of its own.** The search fault returns no errors at all. Availability alone would have passed it.
- **One set of rules for people and pipelines.** `python -m cutovergate` gives the same decision as the page and exits 1 to stop a release.

## Technical details

- Python 3.11 and FastAPI, with one static page and no front end build.
- `slo.py` holds the arithmetic and the gate. `canary.py` generates one hour of split traffic from a fixed seed. `artifacts.py` writes the alert rules, the weight change and the review draft.
- `monitoring/slo-rules.yml` holds Prometheus multiwindow burn rate rules for every service. A test fails if it drifts from the generator.
- `infra/main.tf` holds the Route 53 weighted records that `aws_weight` drives.
- `/metrics` exposes the 5% step of every service in Prometheus text format. `/health` answers the platform check.
- Tests cover the burn rate arithmetic, both faults and their fixes, the hold on low traffic, the exit codes, the API and the match between the gate steps and Terraform.
- Not included: nothing calls AWS, the Terraform has not been applied, no Prometheus server runs, and the traces are modelled rather than collected.

Run it:

```sh
pip install -e . && uvicorn cutovergate.api:app --port 8080
```
