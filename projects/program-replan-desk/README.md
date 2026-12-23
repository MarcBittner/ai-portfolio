# program-replan-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://program-replan-desk-demo.tanglement.dev

![program status screen with release dates, cost and three options](docs/screenshot.png)

Someone running a large software rollout for a client has to answer quickly when something the client owes is late: which release moves, what it costs, and what the client must decide. This demo works that out for a phone company moving to a new order system, and writes the weekly update. All data is invented.

## Try it

1. Open the page. **Client billing API sandbox is late by** is set to **10 working days**, and Release 2 shows **4 days late**.
2. In **Decision for the client product owner**, press **Choose** next to **Narrow Release 2**. The date returns to **on time**, and the optional work moves to R3 in the release plan.
3. Under **Is the release ready?**, tick the four boxes for Release 2. It changes to **Ready to decide: go**.
4. Press **Copy update** to take the client note, which records the decision.
5. Set the delay to **15 working days**. No option keeps the date, so the recommendation is the one that is least late.

## Why it is built this way

- Dates are calculated from dependencies, people and test environments, not typed in. A slip moves only the work that depends on it.
- Cost at completion and margin are recalculated for every option, so a decision is never about dates alone.
- The recommendation is a stated rule: keep the plan if it is on time; otherwise take the on-time option with the best margin; otherwise the least late one.
- A release is not ready while it is late or a launch check is open, including who makes the launch decision.

## Technical details

- Python 3.11 and FastAPI (`/api/plan`, `/docs`), with one page of plain HTML and JavaScript.
- The scheduler places tasks in priority order as soon as their inputs, a person with the role and, for testing, an environment are free. It is a simple greedy schedule, not an optimiser.
- The server keeps no state: the delay, the chosen option and the ticked checks travel with each request.
- Tests (pytest) cover dependency and capacity limits, the slip, the recommendation rule, the readiness verdict and the HTTP limits.
- Not included: sign-in, editing tasks, saving decisions, links to an issue tracker.

```sh
docker build -t program-replan-desk . && docker run -p 8080:8080 program-replan-desk
```
