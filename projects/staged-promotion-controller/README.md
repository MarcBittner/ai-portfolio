# staged-promotion-controller

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://staged-promotion-controller-demo.tanglement.dev

![a production rollout halted by a failed health check in one EU cluster](docs/screenshot.png)

A platform team has to get a new version of a service onto many Kubernetes clusters in several regions without breaking all of them at once, and later show an auditor who approved what. This controller moves a release from dev to staging to production one wave at a time, stops at the first unhealthy cluster, undoes hand edits, and keeps a tamper-evident record of every change. The fleet and releases are invented and the clusters are simulated.

## Try it

1. Press **Reset fleet**. With **Release** on `v2.4.0` and **Acting as** on `release engineer`, press **Promote to prod**. It is refused, because the release has not been verified in staging.
2. Press **Promote to dev** and wait for **Complete**. Then press **Promote to staging** and wait for **Complete**.
3. Press **Promote to prod**, then **Approve**. That is refused too: the person who asked cannot approve. Set **Acting as** to `on-call lead` and press **Approve**. The Asia and US waves go green, the first EU clusters turn **Degraded**, and the promotion reads **Halted** with the reason. `prod-euw1-b` is never touched.
4. Press **Roll back**. Production returns to `v2.3.0`. To ship the fix, choose `v2.4.1`, set **Acting as** to `release engineer`, promote to dev, staging and prod as before, and approve as `on-call lead`. Press **Freeze eu-west-1** first to see that wave held until you lift it.
5. Press **Hand-edit** on `prod-use1-a`. The change record shows the drift and the controller putting the Git version back. Press **Download evidence for this release** for the file an auditor would read.

## Why it is built this way

- The controller reads what is in Git and what is running, then takes one small step. Running it twice does no harm, so a restart or a missed event cannot leave a rollout half decided.
- Production goes in waves of at most two clusters at a time, and one failed health check stops everything that has not started. A bad release reaches as few customers as possible.
- The rules are checked by the server, not the buttons: no skipping a stage, no approving your own change, one open promotion per stage.
- Each record entry includes a hash of the one before it. Editing or removing an old line breaks the chain, and the page says where.

## Technical details

- Go 1.22, `net/http`, PostgreSQL through `pgx`, and the Kubernetes `client-go` rate-limited work queue with exponential backoff. One static page in plain JavaScript, served by the same binary.
- Two reconcilers share the queue: one per cluster (sync, health check, drift) and one per promotion (which clusters change next). A database index allows only one open promotion per stage.
- The **Manifest** button shows each cluster's desired state as an Argo CD `Application`. Separation of duties and the change record follow the shape of SOC 2 change-management controls.
- Tests cover the gate rules, wave planning, freeze and halt, the hash chain, and, against a real PostgreSQL, the halted rollout with rollback, drift repair, and the API.
- Not included: a real Kubernetes API or Argo CD, a real Git remote, sign-in (the two roles are a menu), and more than one application. This is not a compliance certification.

Run it: `docker build -t spc . && docker run --rm -p 8080:8080 spc`, then open http://localhost:8080.
