# builder-agent-workflows

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://builder-agent-workflows-demo.tanglement.dev

![runs, a CI speed-up waiting for approval, and its steps](docs/screenshot.png)

A platform team wants an agent to do delivery chores, such as speeding up a slow build or releasing a service, without breaking what runs underneath. This demo runs those chores as step-by-step workflows that retry, stop for a person before anything risky, and keep a record. The services, timings and failures are invented.

## Try it

1. Press **Reset sample data**. Three runs appear: one succeeded, one in **dead letter** and one that **needs approval**.
2. Choose **Workflow** *Speed up a slow CI pipeline*, **Service** *card-authorizer*, type `demo-1` in **Request key** and press **Start run**. The two planning steps run side by side and the run stops at *Merge to main*.
3. Press **Approve**. The run succeeds and the log shows the pipeline going from 52 to 27 minutes. Press **Start run** again: the same key starts nothing new.
4. Choose *Release through a canary*, set **Inject a fault** to *Outage*, type `demo-2` and press **Start run**. After four tries the run moves to dead letter. Press **Replay from dead letter**: finished steps are not repeated.
5. Set the fault to *Bad change*, type `demo-3` and press **Start run**. The canary error rate is too high, so the run is rolled back and never promoted.

## Why it is built this way

- A workflow is data: steps, what each one needs, and which need a person. A new chore is a new list, not new orchestration code.
- Timeouts and bad changes are different errors. A timeout is retried with growing waits; a bad change is undone at once, because retrying cannot fix it.
- Every request carries a key. A queue or a nervous client can deliver it twice and it still ships once.
- The approval gate lives in the engine, so no screen or API call can skip it.

## Technical details

- TypeScript on Node 22, NestJS 11 REST API. The page is plain TypeScript compiled by `tsc`.
- `src/engine.ts` schedules ready steps in parallel, retries, holds for approval, dead-letters, replays and rolls back. `src/workflows.ts` defines the two workflows.
- The agent's plans are fixed rules, not a language model, and the CI system, cluster and git host are simulated.
- State is in memory: it resets on restart and visitors share it.
- Tests (`node --test`) cover approval, rejection, retries, dead letter and replay, rollback, duplicate requests and the HTTP API.
- Not included: sign-in, a durable queue, running across several instances.

```sh
docker build -t builder-agent-workflows . && docker run -p 8080:8080 builder-agent-workflows
```
