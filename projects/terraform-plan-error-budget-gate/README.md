# terraform-plan-error-budget-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://terraform-plan-error-budget-gate-demo.tanglement.dev

![a release held because its plan would delete a live data store](docs/screenshot.png)

A team that runs software for shared construction drawings wants to release often without losing anyone's work in the middle of a review session. The people who manage that need to know, before each release, whether it is safe, and to have it undo itself if it is not. This demo checks four invented releases, rolls them out and keeps the follow-up. All data is invented and the traffic is simulated.

## Try it

1. Press **Reset sample data**, then **Check release**. REL-202 is held: the plan would delete a live cache and open its port to the internet. **Start rollout** stays off.
2. Press **Load corrected plan**, **Check release**, **Start rollout**. It goes out at 5%, 25%, 50% and 100% of traffic.
3. Choose **REL-203**, press **Check release**, then **Start rollout**. Errors jump at 25% and it is rolled back. The screen shows the error budget saved.
4. Under **Post-incident reviews**, fill **Cause**, **Follow-up action** and **Owner**, then press **Close review**.
5. Choose **REL-204** and press **Check release**. It is held for broad access and a missing runbook, and shows the monthly cost of the added GPU nodes.

## Why it is built this way

- The check reads the Terraform plan itself, so it judges what will change rather than what the request says will change.
- Rollback is decided by burn rate (how fast the error budget is being spent), with a limit of 14.4 times. A small service and a strict one are then held to their own targets.
- The server refuses to roll out a held release. The disabled button is only a convenience.
- A review cannot close without a cause, an action and an owner.

## Technical details

- Go 1.22, standard library only. One binary serves the JSON API and a single HTML page.
- Plan rules: deleting or replacing a data store, ports other than 443 open to the internet, wildcard IAM actions, plain text secrets, added GPU nodes and their cost, single replicas.
- State is held in memory, shared by visitors and reset on restart. Delivery figures come from 41 invented past releases plus the ones you run.
- Tests cover the rules, the hold, rollout and rollback paths and the HTTP status codes, and run in CI.
- Not included: sign-in, a real cluster or metrics source, plan modules beyond the rules above.

```sh
docker build -t release-gate . && docker run -p 8080:8080 release-gate
```
