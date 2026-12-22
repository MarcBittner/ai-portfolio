# multicloud-database-service-controller

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://multicloud-database-service-controller-demo.tanglement.dev

![a production database on Google Cloud after a failover, with three nodes ready and no acknowledged writes lost](docs/screenshot.png)

A team that sells databases as a service has to create them on three different clouds, keep them running when a machine dies, and notice when someone changes a setting by hand. This demo is a small version of the software that does that: you ask for a MariaDB database, it checks the request against platform rules, builds it step by step and repairs it. The cloud is simulated and all data is invented.

## Try it
1. Set **Database nodes** to `1` and **Allowed networks (CIDR)** to `0.0.0.0/0`, then press **Create database**. It is refused, with both reasons listed.
2. Put back `3` and `10.20.0.0/16` and press **Create database**. `payments-prod` appears as *Pending*. Press **Run until ready**: one primary and two standbys in three zones. Open the **Terraform** and **Kubernetes** tabs to see the files for it.
3. Press **Kill primary**, then **Run next step**. The most caught-up standby is promoted and the log says how many acknowledged writes were lost (none). **Run until ready** builds a replacement standby.
4. Press **Edit backup setting by hand**, then **Run until ready**. The controller spots the difference and puts the retention back.
5. Press **Cloud out of capacity**, **Change size to large**, then **Run until ready**: the state is *Blocked* and no node is touched. Press **Capacity restored** and **Run until ready**: standbys are resized one at a time, then the primary after a planned switchover.

**Reset sample data** starts over.

## Why it is built this way
- The caller describes what they want and a loop moves the cloud toward it, one action per step. The same loop handles creation, a dead node, a resize and a hand edit, and it can be stopped and resumed at any step.
- Every broken rule is returned at once, with the field name, so a caller or a front end can fix them in one round.
- Standby promotion picks the highest transaction id. With semi-synchronous replication one standby holds every acknowledged write, so the choice decides whether data is lost.
- A create request with the same `Idempotency-Key` returns the first result, so a retried call cannot make a second database.

## Technical details
- Go 1.22, standard library only. REST API under `/v1`; the **API calls** tab shows what each button sends.
- `controller.go` is the reconcile loop, `spec.go` the rules, `render.go` the Terraform and Kubernetes output.
- `terraform/modules/{aws,gcp,azure}`: node pool, firewall rule on port 3306 and backup bucket for each cloud. The generated root and these modules passed `terraform validate` (1.9) by hand; CI does not run it.
- Kubernetes output: StatefulSet spread across zones, headless Service and PodDisruptionBudget.
- State is held in memory, one workspace per browser; API clients can name one with `X-Workspace`.
- Tests cover the rules, zone spread, failover, drift, blocked capacity, resize order, delete, idempotency, and that the generated module arguments match the declared Terraform variables.
- Not included: real cloud calls, real database processes, replication setup inside the pods, sign-in, stored state.

```sh
docker build -t dbservice . && docker run -p 8080:8080 dbservice
```
