# monitor-gated-releases

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://monitor-gated-releases-demo.tanglement.dev

![release board after a rollback at evening peak](docs/screenshot.png)

A marketplace that sells live advice sessions by phone and chat loses money and trust when a release breaks payments or call connection at the busiest hour. The people who run its systems need a release to move from dev to test to production only while the monitoring says it is healthy, and to undo itself when it is not. This demo shows that on four invented services. All data is invented and every measurement is simulated.

## Try it

1. With **checkout-payments** selected, type your name in **Approver**, leave **Traffic** on **Evening peak** and press **Promote to production**. It rolls back in minute 4: failed requests pass the 2% limit. The same release passed test.
2. Press **Build 4.8.1 with the fix**, then **Promote to test**, then **Promote to production**. Production now reads 4.8.1.
3. Select **advisor-availability** and press **Promote to test**. It stops because the monitors return no data. Press **Reinstall Datadog agent**, then **Promote to test** again.
4. Select **call-routing** and press **Promote to production**. It is refused: the database restore was last tested 47 days ago. Press **Record restore test**, then promote again.
5. Press **Pipeline (Azure DevOps)** and **Monitors (Terraform)** to read the code behind the screen.

**Reset sample data** starts over. Visitors share one board.

## Why it is built this way

- Missing data fails a stage. A dead monitoring agent looks exactly like a quiet, healthy service.
- Production is watched at real traffic, because a connection pool that is too small passes test and a quiet morning. Choose **Quiet morning** after a reset to see that bad release get through.
- Monitors are generated from one service list, so the screen and the Terraform cannot disagree. A test fails if the committed file is stale.
- The pipeline records the last good revision before it deploys, so rollback does not depend on anyone remembering it.

## Technical details

- Python 3.11 and FastAPI, with a plain HTML page. State is in memory and resets on restart.
- `azure-pipelines.yml`: build, then dev, test and prod. Each stage deploys with AWS CodeDeploy, runs `scripts/gate.py` against the Datadog monitor API, and redeploys the last good revision if that fails. Production approval is set on the Azure DevOps environment.
- `terraform/monitors.tf`: Datadog monitors for errors, p95 latency and healthy hosts, for each service and stage.
- Tests cover the promotion rules, the API, `gate.py` against a local stand-in for the Datadog API, the generated Terraform and the shape of the pipeline file.
- Not included: the services themselves, the AWS resources and sign-in. The pipeline has not been run in an Azure DevOps organisation, and the monitors have not been applied to a Datadog account.

```sh
pip install -e . && python -m releasegate
```
