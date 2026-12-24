# Service takeover roadmap

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://service-handover-roadmap-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

A mobile game studio wants to run its own live services, which outside teams run today. This
planner shows which service the studio can take over in which quarter, and what moves when
priorities change.

**Live demo: [service-handover-roadmap-demo.tanglement.dev](https://service-handover-roadmap-demo.tanglement.dev)**

The services, people and costs are invented.

![The takeover roadmap with services by quarter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-handover-roadmap/docs/main.webp)

## Try it

1. Read the headline: the studio owns 11 of 11 services by Q2 2028, matchmaking in Q4 2027, and live cost passes the budget.
2. Tick **New region launch in Q2 2027**. **Moved from the agreed plan** lists what moves, with matchmaking slipping to Q1 2028.
3. Tick **Scale match servers down off-peak**. Under **Team and live cost**, the last quarter drops from $352k to $317k, inside the $330k budget.
4. Press **Back to the agreed plan**, then choose **In-game chat** under **Take over first**. Chat moves to Q1 2027 and ranked ladder slips.
5. Press **Back to the agreed plan**, press **Matchmaking** in **Roadmap**, and tick its four open checks one at a time, from **Dashboards and alerts live** to **Two engineers trained for on-call**. The takeover moves from Q4 2027 to Q3 2027.

## What it does

| Part | What it does |
|---|---|
| What changes | Region launch, slow hiring, off-peak scaling, feature time, rotation size, hires and what goes first |
| Headline | Services owned by the end, the matchmaking quarter and when cost passes the budget |
| Moved from the agreed plan | Takeovers that now land at a different time, with the old and new date |
| Roadmap | When each service is taken over, time spent in earlier quarters, and why one does not fit |
| Readiness checks | The checks for the selected service; tick them one at a time to mark them passed |
| Team and live cost | Engineers running and spare per discipline, and monthly cost against the budget |

## Why it is built this way

- **On-call needs a large enough team.** Work on a service players cannot play without starts only when its discipline has at least the chosen number of engineers. The count is the discipline's team that quarter, not its spare time. A service already taken over stays taken over if the team shrinks later.
- **Open readiness checks become time.** Each open check adds a quarter of one engineer's quarter to the work, so missing runbooks and drills can push dates. All checks cost the same.
- **Dependencies come first.** A service is not started until the services it needs are owned. It can start in the same quarter they are finished.
- **Changes are measured against the agreed plan.** The planner builds both and lists takeover quarters that differ. A change in cost or spare time alone is not listed.

![A moved plan with the list of slipped takeovers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-handover-roadmap/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page: HTML and JavaScript] -->|POST /api/plan| S[Go HTTP server]
  B -->|GET /api/setup| S
  S --> P[Scheduler in internal/plan]
  P --> D[(Services and team, written in code)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go, standard library `net/http` |
| Page | HTML, CSS and JavaScript, embedded in the binary |
| Data | Services and team in `internal/plan/data.go`; quarters and limits in `internal/plan/plan.go` |
| Tests | Go `testing` |

## Run it

Needs Go 1.22 or later. Open http://localhost:8080 after the last command.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/service-handover-roadmap
go test ./...
go run .
```

## Technical details

- **Scheduler:** goes quarter by quarter from Q1 2027 to Q2 2028, giving spare engineer time to services in priority order. It does not search for the best order.
- **Spare time:** each quarter starts with engineers times the share not spent on new features, less the load of services already owned, and not below zero.
- **Privacy and state:** the browser sends the whole scenario after each change and the server stores none of it.
- **API:** `GET /api/setup`, `POST /api/plan` and `GET /health`.
- **Tests:** cover dependency order, the on-call rule, delays from a launch and slow hiring, the cost budget, input checks and the HTTP routes.
- **Not included:** saving scenarios, sign-in, dates finer than a quarter, importing real team or cost data.
