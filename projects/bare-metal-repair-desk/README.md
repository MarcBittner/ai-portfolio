# bare-metal-repair-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bare-metal-repair-desk-demo.tanglement.dev

![repair desk screen](docs/screenshot.png)

A company that rents out whole physical servers gets alerts about broken ones all day. Some can be repaired by a script. Some would reboot a machine a customer is using. Some are one rack-wide problem that looks like many small ones. This desk sorts the alerts into those groups, runs only the safe repairs and drafts the review afterwards. The fleet, sites and alerts are invented.

## Try it

1. Press **Reset sample fleet**. The summary line reads 96 servers, 11 faults, and each site shows how much of its error budget is used.
2. Press **Run safe repairs**. Five repairs run. One server waits for a free slot at its site, and one repair that fails its check is handed to an engineer.
3. Select row **sao-r2-07**. A customer rents it, so it reads **Needs customer approval**. Press **Record customer approval**, then **Run repair**. The trace of each step appears.
4. Select row **fra-r3-02**. Three servers in one rack share the fault, so it reads **Held: shared cause**. Press **Open one rack incident**.
5. Select row **dal-r3-01** and press **Draft post-incident review**. You get the timeline, follow-up actions and what a person still has to write.

## Why it is built this way

- A rented server is never interrupted without a recorded approval. Each server has one tenant, so there is nowhere to move the work.
- Three or more identical faults in one rack stop the automation. Rebooting them one by one would hide a switch or power problem.
- At most two repairs run at a site in one batch, so a bad repair cannot spread quickly.
- A repair that fails its check is not retried. A person takes it.

## Technical details

- Go 1.22, standard library only. One binary that serves the API and a single HTML page.
- Prometheus text metrics at `/metrics` and alert rules at `/alerts.yml`. Each repair records a list of timed steps under one trace id, shown in the page.
- Runbooks are Markdown files in `runbooks/`.
- Go tests cover the approval rule, the shared-cause hold, the failed check, the site limit, the HTTP handlers, that alert rules use exported metrics and that every fault has a runbook.
- Not included: real servers, real management controllers, a running Prometheus, sign-in or storage. State is in memory, visitors share it, and a restart resets it.

```sh
docker build -t bare-metal-repair-desk . && docker run -p 8080:8080 bare-metal-repair-desk
```
