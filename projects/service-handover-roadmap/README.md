# service-handover-roadmap

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://service-handover-roadmap-demo.tanglement.dev

![takeover roadmap screen](docs/screenshot.png)

A mobile game studio wants to run its own live services, which a co-development partner and a central platform team run today. The engineering lead has to say when the studio can own matchmaking, the match servers and the rest, without risking players. This planner works that out quarter by quarter and shows what moves when priorities change. The services, people and costs are invented.

## Try it

1. Read the headline: the studio owns 11 of 11 services by Q2 2028, matchmaking in Q4 2027, and live cost passes the budget.
2. Tick **New region launch in Q2 2027**. **Moved from the agreed plan** lists each takeover that slips, matchmaking to Q1 2028 among them.
3. Tick **Scale match servers down off-peak**. Under **Team and live cost**, the last quarter drops from $352k to $317k, inside the $330k budget.
4. Press **Back to the agreed plan**, then choose **In-game chat** under **Take over first**. Chat moves to Q1 2027 and ranked ladder slips.
5. Press **Back to the agreed plan**, press **Matchmaking** in **Roadmap**, and tick its four open checks, from **Dashboards and alerts live** to **Two engineers trained for on-call**. The takeover moves from Q4 2027 to Q3 2027.

## Why it is built this way

- A service that players cannot play without is not taken over until its discipline has enough engineers for an on-call rotation.
- Each open readiness check costs engineer time, so unfinished runbooks and drills show up as later dates.
- A service waits for the services it depends on. Matchmaking cannot move before lobby and the match server fleet.
- Every change is compared with the agreed plan, so a slip is stated with its old and new quarter.

## Technical details

- Go 1.22, standard library only. JSON API (`/api/setup`, `/api/plan`, `/health`) and a plain HTML and JavaScript page embedded in one binary.
- `internal/plan` holds the scheduler: a greedy pass over services in priority order, quarter by quarter. It does not search for the best possible order.
- The server keeps no state. The browser sends the whole scenario, so visitors never affect each other.
- Tests cover dependency order, the on-call rule, delays from a launch or slow hiring, the cost budget, input checks and the HTTP routes.
- Not included: saving scenarios, sign-in, part-quarter dates, importing real team or cost data.
- Run it: `docker build -t roadmap . && docker run --rm -p 127.0.0.1:8080:8080 roadmap`
