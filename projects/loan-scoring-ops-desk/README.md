# loan-scoring-ops-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://loan-scoring-ops-desk-demo.tanglement.dev

![loan scoring operations desk with a lagging event stream](docs/screenshot.png)

A manager of a machine learning platform team runs the service that decides small loans while the applicant waits. If the stream of payment events falls behind, the model approves people it should decline. If traffic or a heavier model slows it down, applicants give up waiting. This desk replays an hour of applications, shows which of those happened, and shows what the follow-up work pushes out of the team's quarter. All borrowers, events, models and engineers are invented.

## Try it

1. Read the first screen. **What is happening** is set to *Event stream falls behind*. **Wrong decisions** is red, and the table lists approvals that fresh data would have declined.
2. Tick **Hold decisions on stale features** and press **Replay the hour**. Wrong decisions drop to 0%, and every application is held for manual review. That is the price of the guard.
3. Untick it, choose *Partner launch, 4x traffic* and press **Replay the hour**. **Slowest 1% of decisions** goes over 5 seconds. Set **Scoring replicas** to 6 and replay: it is back under 300 ms.
4. Set **Scoring replicas** back to 2, press **Run release gate** with **Share of traffic for v4** at 10, then at 100. The gate says **Do not promote** both times: v4 ranks risk slightly worse, and at 100% it also misses the latency limit.
5. Scroll to **Team quarter plan**. The incidents you replayed are now committed work, and other items read **deferred**.

## Why it is built this way

- One function builds the features for live scoring and for the fresh-data answer. The only difference is which events have arrived, so a wrong decision is caused by lag and nothing else.
- The guard holds every application when the stream is more than 5 minutes behind. The service cannot know which applicants have a missing event, so it does not guess.
- The release gate checks risk ranking, default rate, score shift and latency together, because a model can pass three of these and still be wrong to ship.
- Incident follow-ups go to the top of the plan and capacity stays fixed, so the cost of an incident is visible as a named item that moved.

## Technical details

- Python 3.12, FastAPI REST API (`/docs`), scikit-learn (gradient boosting and random forest, trained at start on 5,000 invented borrowers), NumPy, one HTML page.
- Features are sliding windows over an in-memory event list. Latency comes from a first-in, first-out queue simulation with an assumed per-request time for each model. It is not a measurement of this server.
- The quarter plan is a greedy fit in priority order.
- Tests cover the lag, the guard, the latency fixes, the release gate and the plan.
- Not included: a real message broker or feature store, sign-in, saved state.

```sh
docker build -t loan-scoring-ops-desk . && docker run -p 8080:8080 loan-scoring-ops-desk
```
