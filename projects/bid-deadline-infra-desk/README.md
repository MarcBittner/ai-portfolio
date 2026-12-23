# bid-deadline-infra-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bid-deadline-infra-desk-demo.tanglement.dev

![change check showing missed bid runs and a safe start time](docs/screenshot.png)

A power trading firm has to file its bids by fixed times each day. The people who run its cloud platform need to know whether an upgrade, a failure or a new project puts those filings at risk. This desk answers that in plain words and builds a quarter plan from the same numbers. All data is invented.

## Try it

1. Under **Check a change before you apply it**, keep **EKS version upgrade** and **Start time** 09:00, then press **Check change**. Two bid runs are missed, and the earliest safe start is 12:15.
2. Press **Check Terraform plan** with the sample plan in the box. At 09:00 one bid run is missed. Set **Start time** to 20:00 and press it again: the plan is safe.
3. Under **What if something fails?**, keep **Dagster control plane**, 08:30 and 90 minutes, then press **Simulate failure**. Two bid runs are missed.
4. Under **What should Infrastructure do this quarter?**, keep 10 in **Engineer weeks available** and press **Build plan**. You get what to do, what waits and why, written for colleagues who do not run infrastructure.

## Why it is built this way

- A bid run needs one unbroken healthy stretch between the data arriving and the deadline. That single rule drives the change check, the failure view and the plan, so they cannot disagree.
- Dependencies are followed all the way down. A network change reaches every bid run that sits on the cluster, even though no bid run names the network.
- A Terraform resource the desk does not recognise is listed for a person to review. It is never counted as safe.
- Projects are ranked by missed bids avoided per engineer week, with the cost of each written next to it, so a large project against a rare failure can be seen to wait.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one static page, no database.
- `engine.py` reads `terraform show -json` output, walks the dependency graph and computes spare minutes per bid run. Changes in one apply are treated as running side by side.
- Tests: pytest on the engine and the API, run in CI.
- Not included: a connection to a live AWS account, Kubernetes cluster, Dagster or Snowflake; weekends and market holidays; sign-in. Outage lengths and failure rates are invented inputs in `data.py`.

```sh
docker build -t bid-deadline-infra-desk . && docker run -p 8080:8080 bid-deadline-infra-desk
```
