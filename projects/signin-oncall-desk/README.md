# On-call desk for a sign-in outage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://signin-oncall-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

When sign-in breaks, the person on call has to find the cause, fix it, check that the fix worked
and tell the next shift. This app is a practice desk for that job, on an imaginary sign-in
service in three regions.

**Live demo: [signin-oncall-desk-demo.tanglement.dev](https://signin-oncall-desk-demo.tanglement.dev)**

All services, customers, traffic and outages are invented.

![The desk with three paging alerts and one short spike](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signin-oncall-desk/docs/main.webp)

## Try it

1. "EU /oauth/token" is already open. Read **Recent changes**, press **Add more pods**, then **Resolve**. It is refused because the error rate is still above the alert limit.
2. Press **Roll back the last deploy**, then **Wait 5 minutes**. The state changes to recovered.
3. Press **Resolve**. A **Review draft** appears with the cause, the timeline and the cost.
4. Read **Handoff note for the next shift**. It lists what is closed and what still needs someone.
5. Press **Open** beside "AP /authorize", press **Rate limit the top tenant**, then **Wait 5 minutes** three times. This slower outage takes longer to clear.

## What it does

| Part | What it does |
|---|---|
| Alerts | Lists four endpoints with their state and how fast each is failing |
| Open incident | Shows a chart, both alert windows, errors by cause and by tenant, and recent changes |
| Act | Offers five actions on a paged outage, each with a written note once pressed |
| Review draft | Writes up a resolved outage |
| Handoff note | Sorts the outages into needs you, closed and watching |

## Why it is built this way

- **A page needs a long and a short window over the limit.** A brief spike fills the short window but not the long one. The desk decides who is paged from the state when the shift opens, so a spike that keeps growing later does not page.
- **Resolve is checked against the error rate.** It is refused until each rule that paged has its short window back under the limit. The long window may still be over.
- **One rule table for the pager and the export.** The alert limits sit in one Go table. The Terraform text is generated from it.
- **The timeline is not typed by hand.** The review timeline lists the actions that were applied, with their times. The cause and follow-up text is written in advance for each outage.

![The review draft after an outage is resolved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signin-oncall-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser keeps the steps taken] --> S[Go server replays them]
  S --> W[Invented outages]
  S --> R[Alert rule table]
  S --> N[Review and handoff text]
  R --> T[Alert rule export]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go standard library |
| Page | HTML, JavaScript and CSS, built into the binary |
| Data | Written in the code |
| Export | The alert rules as infrastructure code text |

## Run it

Needs Go 1.22 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/signin-oncall-desk
go test ./...
go run .   # then open http://localhost:8080
```

## Technical details

**State.** The server keeps no record of a visitor. The browser sends the list of steps and the server replays them, so a reload starts the shift again. A shift may hold up to 200 steps, and one wait is at most 60 minutes.

**Alert maths.** Burn rate is the failed share divided by 0.1%, which matches a 99.9% target. FastBurn is 14.4 times over one hour and five minutes. SlowBurn is 6 times over six hours and thirty minutes.

**Export.** The "Alert rules as Terraform" link, or `go run . -terraform`, prints a `PrometheusRule` inside a `kubernetes_manifest`. It assumes a `signin_requests_total` counter and has not been applied to a cluster.

**Limits.** The effect of each action is scripted. There is no sign-in for the desk, no real metrics and no paging.

**Tests.** Go tests cover which outages page, recovery, refused resolves, the exported limits and several HTTP routes.
