# care-platform-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://care-platform-release-gate-demo.tanglement.dev

![ship or slow down board](docs/screenshot.png)

A team that runs software for behavioral health care has to ship new features without letting crisis alerts or screening forms fail. This board shows, for each service, whether the next change should ship, go out to a few users first, or wait. It also lists failures that keep coming back and the manual chores eating engineers' time. All data is invented.

## Try it

1. Press **Reset sample data**. **Care team worklist** reads **SHIP** and **Crisis escalation alerts** reads **HOLD**.
2. Under **Record an outage**, leave **Care team worklist**, `15` bad minutes and `Expired API certificate`, then press **Record outage**. The worklist turns to **HOLD**, and the certificate appears under **Failures that keep coming back**.
3. Press **Draft postmortem** next to `SQL Server blocking on care plan writes`. You get the three incidents, their share of the error budget and the questions the team still has to answer.
4. In the **Manual work to remove** table, press **Mark automated** on `Collect change evidence for the compliance audit`. The monthly hours drop and the reduction is shown.
5. Press **Show Terraform** on any service to see its objective and two alerts as code.

## Why it is built this way

- The release decision is a few lines of arithmetic, not a judgement or a model, so anyone can check why a change was held.
- A change that fixes reliability can still go to a few users when the budget is spent. A freeze that also blocks the fix makes things worse.
- The alerts in the Terraform come from the same target the board uses, so the two cannot drift apart.
- A repeated cause is grouped automatically, because the third restart is the signal to fix the cause.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). One HTML page with plain JavaScript.
- The sample services are described as running on AWS, Azure and a data center Windows server. Nothing connects to them.
- A 30 day window. Alerts fire at 14.4 times (1 hour) and 6 times (6 hours) the sustainable burn rate.
- The Terraform targets the Datadog provider. It is generated as text and has not been applied to an account.
- `scripts/Restart-StuckAppPool.ps1` is an example PowerShell fix for one chore. It is not run by the demo or its tests.
- Tests cover the budget arithmetic, the decision boundaries, outage recording, the postmortem, chore tracking and the Terraform values. They run in CI.
- Not included: sign-in, a database, live monitoring data. State is in memory, shared by visitors and reset on restart.

```sh
docker build -t care-platform-release-gate . && docker run -p 8080:8080 care-platform-release-gate
```
