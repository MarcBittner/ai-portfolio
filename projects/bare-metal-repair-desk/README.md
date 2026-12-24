# Bare Metal Repair Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bare-metal-repair-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A business that rents out whole physical servers gets alerts about broken ones all day. A
script can fix some of them. Some repairs would restart a machine a customer is using. Some
alerts are one rack problem that looks like many small ones. This desk sorts them, runs only
the safe repairs, and drafts the review afterwards.

**Live demo: [bare-metal-repair-desk-demo.tanglement.dev](https://bare-metal-repair-desk-demo.tanglement.dev)**

The fleet, the alerts and the repairs are invented and simulated.

![The queue after a batch of safe repairs, with each site's error budget](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bare-metal-repair-desk/docs/main.webp)

## Try it

1. Press **Reset sample fleet**. The summary reads 96 servers and 11 faults. Each site shows its "error budget used": the share of the downtime it is allowed in 30 days that is already gone.
2. Press **Run safe repairs**. Five repairs run, and a sixth waits for a free slot at its site. One of the five fails its check and goes to an engineer.
3. Select the row **sao-r2-07**. A customer rents this server, so it reads "Needs customer approval". Press **Record customer approval**, then **Run repair**. A trace lists each step and its minutes.
4. Select **fra-r3-02**. Three servers in its rack share the fault, so it reads "Held: shared cause". Press **Open one rack incident** to page the network engineer once.
5. Select **dal-r3-01**, the repair that failed, and press **Draft post-incident review**. You get the timeline, two follow-up tasks, and a root cause left for a person to write.

## What it does

| Part | What it does |
|---|---|
| Summary and sites | Counts by decision, and the error budget used at each of four sites |
| Open alerts | Every fault with its server, customer, repair and decision |
| Decision and reason | Why a repair may run, must wait, is held, or needs a person |
| Timeline and trace | Who did what and when, and each repair step with its result |
| Review and runbook | A draft review of the incident, and the written steps for that kind of fault |

## Why it is built this way

- **The customer decides when their server goes down.** A repair that interrupts a rented server is refused until an approval is recorded. A reset of the management controller does not interrupt the customer, so it runs without asking.
- **Three alike in one rack stop the automation.** The cause is probably a switch or power, and repairing servers one by one would hide it. An approval cannot lift this hold.
- **A bad repair cannot spread fast.** One batch repairs at most two servers at a site. The rest wait.
- **A failed repair is not tried again.** If the last check fails, the fault goes to a person with the trace attached.
- **The draft does not guess.** The review says what happened. It leaves the root cause blank, because a timeline does not show why.

![Three servers in one rack held for a shared cause, with one incident opened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bare-metal-repair-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> H[Go HTTP server]
  H --> D{Decision rules}
  D -->|safe| R[Simulated repair steps]
  D -->|customer on it| C[Wait for approval] --> R
  D -->|shared fault| I[One rack incident]
  R -->|check passed| F[(Fleet in memory)]
  R -->|check failed| E[Engineer]
  F --> M[Metrics and review draft]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only, built as one binary |
| Page | One HTML file inside the binary |
| Monitoring | Metrics at `/metrics`, and alert rules in `deploy/alerts.yml` |
| Tests | The standard Go test tool |

## Run it

Needs Go 1.22 or newer. Run from this folder.

```bash
go test ./...
go run .   # http://localhost:8080
```

## Technical details

- **Metrics:** open faults, error budget used and repairs by outcome, in the Prometheus text format. The four alert rules cover a fault that interrupts a rented server, a rack with three alike, a budget over 80% used, and a failed repair. No Prometheus server is included.
- **Error budget:** the target is 99.9% over 30 days for the rented servers at a site. The bar shows how much of the allowed lost time is gone. A silent management controller is not counted, because the customer's work keeps running.
- **Time:** the clock is simulated. It moves by the longest repair in a batch.
- **Runbooks:** one file for each of the five kinds of fault, in `runbooks/`, served at `/runbooks/{name}`.
- **Data:** kept in memory and shared by all visitors. **Reset sample fleet** or a restart brings it back. No personal data is asked for.
- **Tests:** the approval rule, the rack hold, the failed check, the site limit, the HTTP routes, a runbook for each kind of fault, and alert rules that use only metrics the app exports.
- **Not included:** real servers or management controllers, real paging, sign-in, and storage.
