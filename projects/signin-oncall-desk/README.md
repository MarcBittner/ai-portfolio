# signin-oncall-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://signin-oncall-desk-demo.tanglement.dev

![on-call desk with three paging sign-in alerts](docs/screenshot.png)

When sign-in breaks, the person on call has to find the cause, fix it, prove the fix worked and tell the next shift. This demo is that desk for an imaginary sign-in service in three regions, with three outages in progress and one short blip that rightly pages nobody. All data is invented.

## Try it

1. `EU /oauth/token` is already open. Read **Recent changes**, click **Add more pods**, then **Resolve**. It is refused because people still cannot sign in.
2. Click **Roll back the last deploy**, then **Wait 5 minutes**. The state changes to `recovered`.
3. Click **Resolve**. A **Review draft** appears with the cause, the timeline and the cost.
4. Read **Handoff note for the next shift**. It lists what is closed and what still needs someone.
5. Click **Open** beside `AP /authorize`, click **Rate limit the top tenant**, then **Wait 5 minutes** three times. This slow outage takes longer to clear.

## Why it is built this way

- An alert needs both a long and a short window over the limit. The long one ignores blips; the short one lets the alert stop soon after the fix.
- **Resolve** is checked against the error rate, so an incident cannot be closed because someone believes it is fixed.
- The alert limits live in one Go table. The pager and the exported Terraform both come from it, so they cannot drift apart.
- The handoff note and review are written from the record of actions, so nobody retypes them at the end of a shift.

## Technical details

- Go 1.22, standard library only. One static binary serves the JSON API and a plain HTML and JavaScript page.
- The server keeps no state: the browser sends the steps taken and the server replays them, so visitors do not disturb each other.
- Burn rate is the failed share divided by 0.1% (99.9% objective). Rules: 14.4x over 1h and 5m, 6x over 6h and 30m.
- `GET /api/alerts.tf`, or `go run . -terraform`, prints a `PrometheusRule` as a Terraform `kubernetes_manifest`. It assumes a `signin_requests_total` counter and has not been applied to a cluster.
- Tests cover which outages page, that only the right action recovers each one, that early resolve is refused, the exported limits and the HTTP routes.
- Not included: sign-in for the desk itself, real metrics, paging delivery.

```sh
docker build -t signin-oncall-desk . && docker run -p 8080:8080 signin-oncall-desk
```
